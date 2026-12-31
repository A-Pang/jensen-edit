import AVFoundation
import Vision
import Foundation
let path=CommandLine.arguments[1]
let step=Int(CommandLine.arguments[2])!
let asset=AVURLAsset(url: URL(fileURLWithPath:path))
let track=try await asset.loadTracks(withMediaType: .video).first!
let reader=try AVAssetReader(asset:asset)
let output=AVAssetReaderTrackOutput(track: track, outputSettings:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange])
output.alwaysCopiesSampleData=false
reader.add(output)
reader.startReading()
let faceReq=VNDetectFaceRectanglesRequest()
var i=0
while let sample=output.copyNextSampleBuffer() {
 defer {i += 1}
 if i%step != 0 {continue}
 autoreleasepool {
  guard let pix=CMSampleBufferGetImageBuffer(sample) else {return}
  let time=CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(sample))
  let req=VNImageRequestHandler(cvPixelBuffer:pix,orientation:.up,options:[:])
  do {try req.perform([faceReq])}catch {exit(2)}
  let faces = (faceReq.results ?? []).sorted{ $0.boundingBox.width > $1.boundingBox.width }
  var line="\(i) \(time) \(faces.count)"
  for f in faces {
   let b=f.boundingBox
   line+=" \(b.midX*1280) \((1-b.midY)*720) \(b.width*1280) \(b.height*720) \(f.roll?.doubleValue ?? 0) \(f.yaw?.doubleValue ?? 0) \(f.confidence)"
  }
  print(line)
  if i%90==0 {fflush(stdout)}
 }
}

if reader.status != .completed {exit(3)}
