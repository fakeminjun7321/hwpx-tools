import CoreGraphics
import Foundation
import ImageIO
import Vision

struct OCRLine: Codable {
    let text: String
    let confidence: Float
    let x: Double
    let y: Double
    let width: Double
    let height: Double
}

struct OCRPage: Codable {
    let path: String
    let pixelWidth: Int
    let pixelHeight: Int
    let lines: [OCRLine]
}

func imageSize(url: URL) -> (Int, Int) {
    guard
        let source = CGImageSourceCreateWithURL(url as CFURL, nil),
        let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any]
    else {
        return (0, 0)
    }

    let width = props[kCGImagePropertyPixelWidth] as? Int ?? 0
    let height = props[kCGImagePropertyPixelHeight] as? Int ?? 0
    return (width, height)
}

func recognize(url: URL, languages: [String]) throws -> OCRPage {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = languages
    request.minimumTextHeight = 0.008

    let handler = VNImageRequestHandler(url: url, options: [:])
    try handler.perform([request])

    let (pixelWidth, pixelHeight) = imageSize(url: url)
    let observations = request.results ?? []
    let lines = observations.compactMap { observation -> OCRLine? in
        guard let candidate = observation.topCandidates(1).first else {
            return nil
        }
        let box = observation.boundingBox
        return OCRLine(
            text: candidate.string,
            confidence: candidate.confidence,
            x: box.origin.x,
            y: 1.0 - box.origin.y - box.size.height,
            width: box.size.width,
            height: box.size.height
        )
    }

    return OCRPage(
        path: url.path,
        pixelWidth: pixelWidth,
        pixelHeight: pixelHeight,
        lines: lines
    )
}

var languages = ["ko-KR", "en-US"]
var imagePaths: [String] = []
var index = 1

while index < CommandLine.arguments.count {
    let arg = CommandLine.arguments[index]
    if arg == "--languages" {
        index += 1
        if index >= CommandLine.arguments.count {
            fputs("Missing value for --languages\n", stderr)
            exit(2)
        }
        languages = CommandLine.arguments[index]
            .split(separator: ",")
            .map { String($0).trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
    } else {
        imagePaths.append(arg)
    }
    index += 1
}

if imagePaths.isEmpty {
    fputs("Usage: vision_ocr --languages ko-KR,en-US image1.jpg image2.jpg\n", stderr)
    exit(2)
}

do {
    let pages = try imagePaths.map { path in
        try recognize(url: URL(fileURLWithPath: path), languages: languages)
    }
    let encoder = JSONEncoder()
    encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
    let data = try encoder.encode(pages)
    FileHandle.standardOutput.write(data)
    FileHandle.standardOutput.write("\n".data(using: .utf8)!)
} catch {
    fputs("OCR failed: \(error)\n", stderr)
    exit(1)
}
