// Local-only Apple Vision bridge. Coordinates are normalized, top-left origin.
import Foundation
import Vision
import CoreImage
import CoreVideo

struct Failure: Error { let message: String }
func fail(_ message:String) throws -> Never { throw Failure(message:message) }
let context=CIContext()
func png(_ image:CIImage) throws -> Data {
 guard let d=context.pngRepresentation(of:image,format:.RGBA8,colorSpace:CGColorSpaceCreateDeviceRGB()) else {try fail("无法编码蒙版")};return d
}
func mean(_ image:CIImage, _ box:CGRect)->Float {
 let area=image.cropped(to:box).applyingFilter("CIAreaAverage",parameters:[kCIInputExtentKey:CIVector(cgRect:box)])
 var pixel=[Float](repeating:0,count:4)
 context.render(area,toBitmap:&pixel,rowBytes:16,bounds:CGRect(x:0,y:0,width:1,height:1),format:.RGBAf,colorSpace:CGColorSpaceCreateDeviceRGB())
 return pixel[0]
}
func run() throws -> [String:Any] {
 let bytes=FileHandle.standardInput.readDataToEndOfFile()
 guard let input=try JSONSerialization.jsonObject(with:bytes) as? [String:Any],let text=input["image"] as? String,let data=Data(base64Encoded:text),let image=CIImage(data:data,options:[.applyOrientationProperty:true]) else {try fail("输入图片无效")}
 let handler=VNImageRequestHandler(ciImage:image,options:[:]);let detect=VNDetectFaceLandmarksRequest();try handler.perform([detect])
 let faces=(detect.results ?? []).sorted{ $0.boundingBox.midX < $1.boundingBox.midX }
 func points(_ r:VNFaceLandmarkRegion2D?,_ b:CGRect)->[[Double]] {
  guard let r=r else {return []}
  return (0..<r.pointCount).map{let p=r.normalizedPoints[$0];return [Double(b.minX)+Double(p.x)*Double(b.width),1-(Double(b.minY)+Double(p.y)*Double(b.height))]}
 }
 let records:[[String:Any]]=faces.enumerated().map{ i,f in
  let b=f.boundingBox;let l=f.landmarks
  return ["id":i,"box":["x":b.minX,"y":1-b.maxY,"width":b.width,"height":b.height],"landmarks":["leftEye":points(l?.leftEye,b),"rightEye":points(l?.rightEye,b),"leftEyebrow":points(l?.leftEyebrow,b),"rightEyebrow":points(l?.rightEyebrow,b),"nose":points(l?.nose,b),"outerLips":points(l?.outerLips,b),"faceContour":points(l?.faceContour,b)]]
 }
 var result:[String:Any]=["faces":records,"engine":"Apple Vision","revision":1]
 if input["mode"] as? String == "detect" {return result}
 if faces.isEmpty {try fail("没有检测到人脸；请改用通用模式或人工修正。")}
 let selected=(input["target_face"] as? Int) ?? (faces.count==1 ? 0 : -1)
 if !faces.indices.contains(selected) {result["status"]="needs_selection";return result}
 let mask:CIImage
 if faces.count==1 {
  let person=VNGeneratePersonSegmentationRequest();person.qualityLevel = .accurate;person.outputPixelFormat=kCVPixelFormatType_OneComponent8;try handler.perform([person])
  guard let buffer=person.results?.first?.pixelBuffer else {try fail("人像分割未返回结果")}
  let raw=CIImage(cvPixelBuffer:buffer)
  mask=raw.transformed(by:CGAffineTransform(scaleX:image.extent.width/raw.extent.width,y:image.extent.height/raw.extent.height)).cropped(to:image.extent)
 } else {
  if #available(macOS 14.0,*) {
   let request=VNGenerateForegroundInstanceMaskRequest();try handler.perform([request])
   guard let observation=request.results?.first else {try fail("无法分离多人轮廓")}
   func faceRect(_ index:Int)->CGRect {let b=faces[index].boundingBox;return CGRect(x:b.minX*image.extent.width,y:b.minY*image.extent.height,width:b.width*image.extent.width,height:b.height*image.extent.height).insetBy(dx:b.width*image.extent.width*0.25,dy:b.height*image.extent.height*0.25)}
   var best:CIImage?;var score:Float=0
   for instance in observation.allInstances {
    let buffer=try observation.generateScaledMaskForImage(forInstances:IndexSet(integer:instance),from:handler);let candidate=CIImage(cvPixelBuffer:buffer)
    let value=mean(candidate,faceRect(selected))
    if value>score {score=value;best=candidate}
   }
   guard let candidate=best,score>0.5 else {try fail("无法匹配选中人物的轮廓")}
   for i in faces.indices where i != selected {if mean(candidate,faceRect(i))>0.45 {try fail("多人轮廓相连，无法可靠独立分离；请先裁切或人工修正。")}}
   mask=candidate
  } else {try fail("多人独立分割需要 macOS 14 或更新版本。")}
 }
 result["mask"]=try png(mask).base64EncodedString();result["status"]="complete";result["target_face"]=selected
 return result
}
do {let result=try run();let data=try JSONSerialization.data(withJSONObject:result,options:[.sortedKeys]);FileHandle.standardOutput.write(data)}
catch {let message=(error as? Failure)?.message ?? error.localizedDescription;let data=try! JSONSerialization.data(withJSONObject:["error":message]);FileHandle.standardOutput.write(data);exit(1)}
