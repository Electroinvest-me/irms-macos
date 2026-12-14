import AppKit
import CryptoKit
import Foundation
import PDFKit
import Security
import LocalAuthentication

enum HelperError: Error {
    case message(String)
}

func thumbprint(_ certificate: SecCertificate) -> String {
    Insecure.SHA1.hash(data: SecCertificateCopyData(certificate) as Data)
        .map { String(format: "%02X", $0) }.joined()
}

func identities(allowInteraction: Bool = false) throws -> [SecIdentity] {
    let context = LAContext()
    context.interactionNotAllowed = true
    var query: [CFString: Any] = [
        kSecClass: kSecClassIdentity,
        kSecMatchLimit: kSecMatchLimitAll,
        kSecReturnRef: true,
    ]
    if !allowInteraction { query[kSecUseAuthenticationContext] = context }
    var result: CFTypeRef?
    let status = SecItemCopyMatching(query as CFDictionary, &result)
    if status == errSecItemNotFound { return [] }
    guard status == errSecSuccess, let found = result as? [SecIdentity] else {
        throw HelperError.message("Keychain nije dostupan (\(status)).")
    }
    return found
}

let publicCertificatePins = [
    "CoreitRootCA.cer": "aab1e660641aa7a0e1fba0c5c89338ea2b47f4f09a78e8de04235992be9d7dd3",
    "CoreitSubCA.cer": "1da81ed2ece25572479f1d2a3decacbb8e84d61f6a3dbff87212f53521359f04",
    "MNEeIDRootCA.cer": "57406cea0c55c1c254ec7c21ca43fc6ea1c5079547f2c35d4afe1e9c9890a518",
    "MNEeIDCA1.cer": "2ef4fdac551b666b1ce9e1d8b958ea730564c6a8c51fe5b04bcc2021d970723c",
]

func publicCertificates(_ names: [String]) throws -> [SecCertificate] {
    let directory = URL(fileURLWithPath: CommandLine.arguments[0])
        .deletingLastPathComponent().appendingPathComponent("public-ca")
    return try names.map { name in
        guard let expected = publicCertificatePins[name],
              let data = try? Data(contentsOf: directory.appendingPathComponent(name)),
              SHA256.hash(data: data).map({ String(format: "%02x", $0) }).joined() == expected,
              let certificate = SecCertificateCreateWithData(nil, data as CFData) else {
            throw HelperError.message("Ugrađeni javni CA sertifikat nedostaje ili je oštećen.")
        }
        return certificate
    }
}

func appAnchors() throws -> [SecCertificate] {
    try publicCertificates(["CoreitRootCA.cer", "MNEeIDRootCA.cer"])
}

func validateCertificate(_ certificate: SecCertificate, request: [String: Any]) throws {
    let flags = CFOptionFlags(kSecRevocationUseAnyAvailableMethod | kSecRevocationRequirePositiveResponse)
    guard let revocation = SecPolicyCreateRevocation(flags) else {
        throw HelperError.message("Provjera opoziva sertifikata nije dostupna.")
    }
    var trust: SecTrust?
    let policies = [SecPolicyCreateBasicX509(), revocation]
    let chain = try certificateChain(certificate).compactMap { value -> SecCertificate? in
        guard let data = Data(base64Encoded: value) else { return nil }
        return SecCertificateCreateWithData(nil, data as CFData)
    }
    guard SecTrustCreateWithCertificates(chain as CFArray, policies as CFArray, &trust) == errSecSuccess,
          let trust else {
        throw HelperError.message("Lanac sertifikata nije moguće provjeriti.")
    }
    // Official national anchors are pinned and scoped to this evaluation.
    // No OS certificate store or system trust setting is changed.
    SecTrustSetAnchorCertificates(trust, try appAnchors() as CFArray)
    SecTrustSetAnchorCertificatesOnly(trust, false)
    let encodedResponses = request["ocsp"] as? [String] ?? []
    guard encodedResponses.count <= 8 else {
        throw HelperError.message("Previše OCSP odgovora.")
    }
    let responses = try encodedResponses.map { value -> Data in
        guard let data = Data(base64Encoded: value), data.count <= 512 * 1024 else {
            throw HelperError.message("Neispravan OCSP odgovor.")
        }
        return data
    }
    if !responses.isEmpty {
        guard SecTrustSetOCSPResponse(trust, responses as CFArray) == errSecSuccess else {
            throw HelperError.message("OCSP odgovor nije moguće provjeriti.")
        }
    }
    // Apple's trust engine verifies responder signatures, times and status.
    // With stapled POST responses, disable implicit network GET retries.
    SecTrustSetNetworkFetchAllowed(trust, responses.isEmpty)
    var error: CFError?
    guard SecTrustEvaluateWithError(trust, &error) else {
        let code = error.map { CFErrorGetCode($0) } ?? 0
        throw HelperError.message("macOS nije potvrdio povjerenje i status opoziva sertifikata (\(code)). Provjerite lanac sertifikata, internet vezu i OCSP/CRL dostupnost.")
    }
}

func certificateOf(_ identity: SecIdentity) throws -> SecCertificate {
    var certificate: SecCertificate?
    guard SecIdentityCopyCertificate(identity, &certificate) == errSecSuccess,
          let certificate else {
        throw HelperError.message("Sertifikat nije dostupan.")
    }
    return certificate
}

func certificateChain(_ certificate: SecCertificate) throws -> [String] {
    var trust: SecTrust?
    // Card tokens may expose only the leaf. Supply verified public CA material
    // so chain building does not depend on an HTTP AIA fetch or OS installation.
    let material = [certificate] + (try publicCertificates([
        "CoreitSubCA.cer", "MNEeIDCA1.cer", "CoreitRootCA.cer", "MNEeIDRootCA.cer",
    ]))
    let status = SecTrustCreateWithCertificates(material as CFArray, SecPolicyCreateBasicX509(), &trust)
    guard status == errSecSuccess, let trust else {
        return [(SecCertificateCopyData(certificate) as Data).base64EncodedString()]
    }
    SecTrustSetAnchorCertificates(trust, try appAnchors() as CFArray)
    SecTrustSetAnchorCertificatesOnly(trust, false)
    SecTrustSetNetworkFetchAllowed(trust, false)
    // Builds a chain from locally available PUBLIC certificates only. Trust is
    // assessed separately; chain construction does not claim certificate trust.
    _ = SecTrustEvaluateWithError(trust, nil)
    let chain = (SecTrustCopyCertificateChain(trust) as? [SecCertificate]) ?? [certificate]
    return chain.map { (SecCertificateCopyData($0) as Data).base64EncodedString() }
}

func listIdentities() throws -> [[String: Any]] {
    try identities().map { identity in
        let certificate = try certificateOf(identity)
        return [
            "Thumbprint": thumbprint(certificate),
            "Subject": SecCertificateCopySubjectSummary(certificate) as String? ?? "Sertifikat",
            "Certificates": try certificateChain(certificate),
        ]
    }
}

func readRequest() throws -> [String: Any] {
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard data.count <= 32 * 1024 * 1024,
          let request = try JSONSerialization.jsonObject(with: data) as? [String: Any] else {
        throw HelperError.message("Neispravan zahtjev za potpis.")
    }
    return request
}

func algorithmFor(_ name: String) throws -> SecKeyAlgorithm {
    switch name {
    case "rsa-sha256": return .rsaSignatureMessagePKCS1v15SHA256
    case "rsa-sha384": return .rsaSignatureMessagePKCS1v15SHA384
    case "rsa-sha512": return .rsaSignatureMessagePKCS1v15SHA512
    case "ecdsa-sha256": return .ecdsaSignatureMessageX962SHA256
    case "ecdsa-sha384": return .ecdsaSignatureMessageX962SHA384
    case "ecdsa-sha512": return .ecdsaSignatureMessageX962SHA512
    default: throw HelperError.message("Algoritam nije podržan.")
    }
}

func reviewDocument(_ request: [String: Any], certificate: SecCertificate) throws -> Bool {
    guard let origin = request["origin"] as? String,
          ["https://irms.tax.gov.me", "local-file"].contains(origin),
          let encoded = request["document"] as? String,
          let document = Data(base64Encoded: encoded), !document.isEmpty,
          let kind = request["kind"] as? String, ["PDF", "XML"].contains(kind) else {
        throw HelperError.message("Nedostaje dokument za pregled.")
    }
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    app.activate(ignoringOtherApps: true)
    let alert = NSAlert()
    alert.messageText = "Potpisivanje \(kind) dokumenta za IRMS"
    let digest = SHA256.hash(data: document).map { String(format: "%02x", $0) }.joined()
    let summary = SecCertificateCopySubjectSummary(certificate) as String? ?? "Sertifikat"
    let source = origin == "local-file" ? "Lokalni fajl izabran u IRMS Mac" : origin
    alert.informativeText = "Zahtjev: \(source)\nSertifikat: \(summary)\nProvjerite dokument ispod prije potpisivanja.\nSHA-256: \(digest)"
    alert.addButton(withTitle: "Odustani")
    let signButton = alert.addButton(withTitle: "Potpiši dokument")
    signButton.keyEquivalent = ""
    let size = NSRect(x: 0, y: 0, width: 690, height: 430)
    if kind == "PDF" {
        guard let pdf = PDFDocument(data: document), pdf.pageCount > 0 else {
            throw HelperError.message("PDF nije moguće prikazati.")
        }
        let view = PDFView(frame: size)
        view.document = pdf
        view.autoScales = true
        view.displayMode = .singlePageContinuous
        alert.accessoryView = view
    } else {
        guard let text = String(data: document, encoding: .utf8) else {
            throw HelperError.message("XML nije UTF-8.")
        }
        let scroll = NSScrollView(frame: size)
        let view = NSTextView(frame: size)
        view.string = text
        view.isEditable = false
        view.isRichText = false
        view.font = NSFont.monospacedSystemFont(ofSize: 12, weight: .regular)
        view.isVerticallyResizable = true
        view.autoresizingMask = [.width]
        scroll.documentView = view
        scroll.hasVerticalScroller = true
        alert.accessoryView = scroll
    }
    return alert.runModal() == .alertSecondButtonReturn
}

func reviewRequest() throws -> [String: Any] {
    let request = try readRequest()
    guard let requested = request["thumbprint"] as? String,
          let algorithmName = request["algorithm"] as? String else {
        throw HelperError.message("Neispravan zahtjev za potpis.")
    }
    _ = try algorithmFor(algorithmName)
    for identity in try identities(allowInteraction: true) {
        let certificate = try certificateOf(identity)
        guard thumbprint(certificate) == requested.uppercased() else { continue }
        try validateCertificate(certificate, request: request)
        guard try reviewDocument(request, certificate: certificate) else {
            throw HelperError.message("Potpisivanje je otkazano.")
        }
        // The helper has NO real-key signing command or Keychain privilege.
        // Signing happens in the main app's code identity after this approval.
        return ["approved": true]
    }
    throw HelperError.message("Izabrani sertifikat više nije dostupan u Keychain-u.")
}

func selfTest() throws -> [String: Any] {
    // Generates a nonpersistent, disposable key. No real identity is accessed.
    let attributes: [CFString: Any] = [kSecAttrKeyType: kSecAttrKeyTypeRSA,
                                      kSecAttrKeySizeInBits: 2048]
    var error: Unmanaged<CFError>?
    guard let key = SecKeyCreateRandomKey(attributes as CFDictionary, &error),
          let publicKey = SecKeyCopyPublicKey(key),
          let publicData = SecKeyCopyExternalRepresentation(publicKey, &error),
          let signature = SecKeyCreateSignature(key, .rsaSignatureMessagePKCS1v15SHA256,
              Data("IRMS Mac disposable-key self-test".utf8) as CFData, &error) else {
        throw HelperError.message("Samoprovjera nije uspjela.")
    }
    return ["message": Data("IRMS Mac disposable-key self-test".utf8).base64EncodedString(),
            "public_key": (publicData as Data).base64EncodedString(),
            "signature": (signature as Data).base64EncodedString()]
}

do {
    let command = CommandLine.arguments.dropFirst().first ?? ""
    let output: Any
    switch command {
    case "list": output = try listIdentities()
    case "review": output = try reviewRequest()
    case "self-test": output = try selfTest()
    case "check":
        let request = try readRequest()
        guard let requested = request["thumbprint"] as? String else {
            throw HelperError.message("Nedostaje identifikator sertifikata.")
        }
        var matched = false
        for identity in try identities() {
            let certificate = try certificateOf(identity)
            if thumbprint(certificate) == requested.uppercased() {
                matched = true
                try validateCertificate(certificate, request: request)
                break
            }
        }
        guard matched else { throw HelperError.message("Sertifikat nije dostupan.") }
        output = ["trustedAndNotRevoked": true]
    default: throw HelperError.message("Nepoznata komanda.")
    }
    let data = try JSONSerialization.data(withJSONObject: output, options: [.sortedKeys])
    FileHandle.standardOutput.write(data)
} catch {
    let message: String
    if case HelperError.message(let text) = error { message = text }
    else { message = "Lokalni potpis nije uspio." }
    let data = try! JSONSerialization.data(withJSONObject: ["error": message])
    FileHandle.standardOutput.write(data)
    exit(1)
}
