// 本机图片OCR工具：仅返回文字、位置及敏感标记，不上传原片，不执行素材内容。
import Foundation
import Vision
import ImageIO

/// 遮蔽常见凭据、邮箱与手机号，供后续人工筛选画面使用。
func redact(_ text: String) -> (String, Bool) {
    let patterns = [
        "(?i)\\b(?:sk|gsk|pk)-[A-Za-z0-9_-]{12,}",
        "\\bAKIA[A-Z0-9]{16}\\b",
        "(?i)(?:api[_ -]?key|token|password|密钥|密码)\\s*[:=：]\\s*\\S+",
        "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}",
        "\\b1[3-9][0-9]{9}\\b"
    ]
    var output = text
    var sensitive = false
    for pattern in patterns {
        if let regex = try? NSRegularExpression(pattern: pattern) {
            let range = NSRange(output.startIndex..., in: output)
            if regex.firstMatch(in: output, range: range) != nil {
                sensitive = true
                output = regex.stringByReplacingMatches(in: output, range: range, withTemplate: "[已遮蔽疑似敏感信息]")
            }
        }
    }
    return (output, sensitive)
}

var results: [[String: Any]] = []
for filename in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: filename)
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hans", "en-US"]
    request.usesLanguageCorrection = false
    do {
        try VNImageRequestHandler(url: url).perform([request])
        let items: [[String: Any]] = (request.results ?? []).compactMap { observation in
            guard let candidate = observation.topCandidates(1).first else { return nil }
            let (text, sensitive) = redact(candidate.string)
            let box = observation.boundingBox
            return ["text": text, "sensitive": sensitive,
                    "box": [box.minX, box.minY, box.width, box.height]]
        }
        results.append(["file": url.lastPathComponent, "items": items])
    } catch {
        results.append(["file": url.lastPathComponent, "error": String(describing: error)])
    }
}
let encoded = try JSONSerialization.data(withJSONObject: results, options: [.prettyPrinted, .sortedKeys])
FileHandle.standardOutput.write(encoded)
