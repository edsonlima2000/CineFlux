# Node.js runtime bundled with CineFlux

- Upstream: official Node.js Windows x64 release 22.23.5.
- Download archive: https://nodejs.org/dist/v22.23.5/node-v22.23.5-win-x64.zip
- Archive SHA-256: 4a191082e9706866830379d577d2cc8a50c776fcd9436a8d061b063ed0d9a0e3
- Extracted node.exe SHA-256: 247e9693d316da9857e44990e5e11709f596f18112251b8026ec6eed80bdf38a
- The official archive contains Node.js, npm, and their license notices. Preserve its LICENSE files when redistributing.
- CineFlux setup verifies the archive and executable hashes, then extracts this runtime under runtime/ inside the project. It does not install or alter Node globally.
