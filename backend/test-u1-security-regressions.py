"""Local-only regressions for transport, bounded export and SemVer ordering."""
import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import Mock,patch
import u1_camera as camera
from u1_companion_info import is_newer


class Security(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.gallery=camera.CameraGallery(Mock(),Path(self.tmp.name)/'gallery')
        self.gallery.transport_key='a'*64
        self.gallery.control_available=True
        handlers=[]
        def server(_,handler): handlers.append(handler);return Mock()
        with patch.object(camera,'CameraGallery',return_value=self.gallery),patch.object(camera,'ThreadingHTTPServer',side_effect=server),patch.object(camera.threading,'Thread'),patch('u1_telegram_control.TelegramControl'):
            camera.start_preview()
        self.Handler=handlers[0]

    def request(self,action,payload,secure=None):
        h=object.__new__(self.Handler);h.path='/?action='+action
        raw=json.dumps(payload).encode()
        h.headers={'Content-Length':str(len(raw)),'X-U1-Camera-Token':self.gallery.token}
        if secure:h.headers['X-U1-Camera-Secure']=secure
        h.rfile=io.BytesIO(raw);h.wfile=io.BytesIO();h.json=Mock()
        h.send_response=Mock();h.send_header=Mock();h.end_headers=Mock()
        h.do_POST();return h

    def test_telegram_secret_rejects_plain_http_and_forged_secure_header(self):
        payload={'botToken':'12345678:'+'X'*32,'chatId':'1234567','enabled':False}
        for header in (None,'https','b'*64):
            h=self.request('telegram_settings',payload,header)
            self.assertEqual(h.json.call_args.args[0],403)
            self.assertFalse(self.gallery.telegram.config()['botToken'])
        h=self.request('telegram_settings',payload,self.gallery.transport_key)
        self.assertEqual(h.json.call_args.args[0],200)
        self.assertTrue(self.gallery.telegram.config()['botToken'])

    def test_gallery_export_streams_valid_zip_without_temporary_archive(self):
        self.gallery.camera.snapshot.return_value=b'\xff\xd8'+b'a'*(2500*1024)+b'\xff\xd9'
        rows=[self.gallery.capture(),self.gallery.capture()]
        with patch('tempfile.SpooledTemporaryFile',side_effect=AssertionError('No temp archive')):
            h=self.request('download',{'ids':[row['id'] for row in rows]})
        self.assertEqual(h.send_response.call_args.args,(200,))
        with zipfile.ZipFile(io.BytesIO(h.wfile.getvalue())) as archive:
            self.assertEqual(len(archive.namelist()),2)
            self.assertIsNone(archive.testzip())
        self.assertNotIn('Content-Length',[call.args[0] for call in h.send_header.call_args_list])

    def test_gallery_rejects_oversized_export_before_response(self):
        self.gallery.camera.snapshot.return_value=b'\xff\xd8image\xff\xd9'
        row=self.gallery.capture()
        with patch.object(camera,'EXPORT_LIMIT',4):
            h=self.request('download',{'ids':[row['id']]})
        h.send_response.assert_not_called()
        self.assertEqual(h.json.call_args.args[0],503)

    def test_semver_release_order_and_build_metadata(self):
        versions=['1.0.0-alpha','1.0.0-alpha.1','1.0.0-alpha.beta','1.0.0-beta','1.0.0-beta.2','1.0.0-beta.11','1.0.0-rc.1','1.0.0']
        for old,new in zip(versions,versions[1:]):
            self.assertTrue(is_newer(new,old));self.assertFalse(is_newer(old,new))
        self.assertFalse(is_newer('v0.1.1-beta.6','v0.1.1'))
        self.assertTrue(is_newer('v0.1.2-beta.1','v0.1.1'))
        self.assertFalse(is_newer('v1.0.0+build2','1.0.0+build1'))
        with self.assertRaises(ValueError):is_newer('1.0.0-01','1.0.0')


if __name__=='__main__':unittest.main()
