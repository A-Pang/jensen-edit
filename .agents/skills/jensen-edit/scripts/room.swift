// Input is the masked, upright 800×720 camera proxy. Output is raw BGRA at the same cadence.
import AVFoundation
import Vision
import CoreImage
import Foundation
let mode=CommandLine.arguments[2]
guard ["wall","soft"].contains(mode) else {exit(1)}
let asset=AVURLAsset(url:URL(fileURLWithPath:CommandLine.arguments[1]))
let track=try await asset.loadTracks(withMediaType:.video).first!
let reader=try AVAssetReader(asset:asset)
let output=AVAssetReaderTrackOutput(track:track,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
reader.add(output)
guard reader.startReading() else {exit(2)}
let segment=VNGeneratePersonSegmentationRequest()
segment.qualityLevel = .accurate
segment.outputPixelFormat=kCVPixelFormatType_OneComponent8
let guideAsset=AVURLAsset(url:URL(fileURLWithPath:CommandLine.arguments[3]))
let guideTrack=try await guideAsset.loadTracks(withMediaType:.video).first!
let guideReader=try AVAssetReader(asset:guideAsset)
let guide=AVAssetReaderTrackOutput(track:guideTrack,outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32BGRA])
guideReader.add(guide)
guard guideReader.startReading() else {exit(2)}
let crop=CGFloat(Int(CommandLine.arguments[4])!)
let alphaFile=try FileHandle(forReadingFrom:URL(fileURLWithPath:CommandLine.arguments[5]))
let seq=VNSequenceRequestHandler()
let cs=CGColorSpace(name:CGColorSpace.sRGB)!
let ci=CIContext(options:[.workingColorSpace:cs,.cacheIntermediates:false])
let bounds=CGRect(x:0,y:0,width:800,height:720)

func blend(_ a:CIImage,_ b:CIImage,_ mask:CIImage)->CIImage{
 a.applyingFilter("CIBlendWithMask",parameters:["inputBackgroundImage":b,"inputMaskImage":mask]).cropped(to:bounds)
}
func linear(_ x:CGFloat,_ y:CGFloat,_ dx:CGFloat,_ dy:CGFloat,_ a:CIColor,_ b:CIColor)->CIImage{
 CIFilter(name:"CISmoothLinearGradient",parameters:["inputPoint0":CIVector(x:x,y:y),"inputPoint1":CIVector(x:x+dx,y:y+dy),"inputColor0":a,"inputColor1":b])!.outputImage!.cropped(to:bounds)
}
let base=linear(65,645,650,-515,CIColor(red:0.94,green:0.922,blue:0.89),CIColor(red:0.572,green:0.552,blue:0.516))
let beam=linear(66,342,43,81,.black,CIColor(red:0.64,green:0.64,blue:0.64))
let wall=blend(CIImage(color:CIColor(red:1,green:0.979,blue:0.922)),base,beam)
var data=Data(count:800*720*4)
var count=0
while let sample=output.copyNextSampleBuffer(){
 try autoreleasepool{
  guard let pix=CMSampleBufferGetImageBuffer(sample),CVPixelBufferGetWidth(pix)==800,CVPixelBufferGetHeight(pix)==720 else {exit(3)}
  guard let ref=guide.copyNextSampleBuffer(),let original=CMSampleBufferGetImageBuffer(ref) else {exit(6)}
  try seq.perform([segment],on:original,orientation:.up)
  guard let map=segment.results?.first?.pixelBuffer else {exit(4)}
  let m=CIImage(cvPixelBuffer:map,options:[.colorSpace:NSNull()])
  let body=m.transformed(by:CGAffineTransform(scaleX:1280/m.extent.width,y:720/m.extent.height)).transformed(by:CGAffineTransform(translationX:-crop,y:0)).clampedToExtent()
    .applyingFilter("CIGaussianBlur",parameters:[kCIInputRadiusKey:1.75])
    .applyingFilter("CIColorControls",parameters:[kCIInputContrastKey:1.19,kCIInputBrightnessKey:-0.012]).applyingFilter("CIColorClamp").cropped(to:bounds)
  guard let alpha=try alphaFile.read(upToCount:800*720),alpha.count==800*720 else {exit(7)}
  let visor=CIImage(bitmapData:alpha,bytesPerRow:800,size:bounds.size,format:.L8,colorSpace:nil)
  let mask=visor.applyingFilter("CIMaximumCompositing",parameters:[kCIInputBackgroundImageKey:body])
  let frame=CIImage(cvPixelBuffer:pix)
  let backdrop:CIImage
  if mode=="soft" {
   backdrop=frame.clampedToExtent().applyingFilter("CIGaussianBlur",parameters:[kCIInputRadiusKey:31])
    .applyingFilter("CIColorControls",parameters:[kCIInputSaturationKey:0.33,kCIInputContrastKey:0.80,kCIInputBrightnessKey:0.04]).cropped(to:bounds)
  }else{backdrop=wall}
  let img=blend(frame,backdrop,mask)
  data.withUnsafeMutableBytes{buf in ci.render(img,toBitmap:buf.baseAddress!,rowBytes:3200,bounds:bounds,format:.BGRA8,colorSpace:cs)}
  try FileHandle.standardOutput.write(contentsOf:data)
  count+=1
 }
}
if reader.status != .completed || count==0 {exit(5)}
