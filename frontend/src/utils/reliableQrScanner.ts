import QrScanner from 'qr-scanner'

// Use the same software decoder for photos and video. Avoid inconsistent
// experimental BarcodeDetector implementations on mobile browsers.
QrScanner.createQrEngine = async () => {
  const { createWorker } = await import('qr-scanner/qr-scanner-worker.min.js')
  return createWorker()
}
export default QrScanner
