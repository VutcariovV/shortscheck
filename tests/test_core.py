import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from shortscheck.core import Rules, analyze, check_subtitles, measure, write_csv

def metadata(duration=65, w=1080, h=1920, audio=True):
    streams = [{"codec_type":"video","codec_name":"h264","width":w,"height":h,
                "avg_frame_rate":"30/1","duration":str(duration)}]
    if audio:
        streams.append({"codec_type":"audio","codec_name":"aac","duration":str(duration),"channels":2})
    return {"format":{"duration":str(duration),"format_name":"mov,mp4,m4a","size":"100000"},"streams":streams}

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.video = self.root / "PC_01_Final.mp4"
        self.srt = self.root / "PC_01_RO.srt"
        self.srt.write_text("1\n00:00:00,500 --> 00:00:02,000\nHello!\n", encoding="utf-8")
    def tearDown(self):
        self.temp.cleanup()
    def test_valid(self):
        self.assertEqual(measure(self.video, metadata(), Rules(require_srt=True)).status, "PASS")
    def test_exactly_sixty_fails(self):
        self.assertEqual(measure(self.video, metadata(duration=60), Rules()).status, "FAIL")
    def test_horizontal_fails(self):
        self.assertEqual(measure(self.video, metadata(w=1920,h=1080), Rules()).status, "FAIL")
    def test_rotation(self):
        data=metadata(w=1920,h=1080)
        data["streams"][0]["side_data_list"]=[{"rotation":90}]
        self.assertEqual(measure(self.video,data,Rules()).status,"PASS")
    def test_missing_audio(self):
        self.assertEqual(measure(self.video, metadata(audio=False), Rules()).status, "FAIL")
    def test_audio_length(self):
        data=metadata()
        data["streams"][1]["duration"]="60"
        self.assertEqual(measure(self.video,data,Rules()).status,"WARN")
    def test_outside_subtitle(self):
        self.srt.write_text("1\n00:00:00,000 --> 00:01:06,000\nhello")
        self.assertEqual(check_subtitles(self.srt,65)[0].level,"FAIL")
    def test_invalid_timestamp(self):
        self.srt.write_text("1\n00:99:00,000 --> 00:99:01,000\nhello")
        self.assertEqual(check_subtitles(self.srt,65)[0].level,"FAIL")
    def test_overlapping_subtitles(self):
        self.srt.write_text("1\n00:00:00,000 --> 00:00:02,000\nhello\n\n2\n00:00:01,000 --> 00:00:03,000\nworld")
        self.assertTrue(any(f.level=="WARN" for f in check_subtitles(self.srt,65)))
    def test_missing_file(self):
        self.assertEqual(analyze(self.video).status, "FAIL")
    def test_bad_rules(self):
        with self.assertRaises(ValueError):
            Rules(min_seconds=float("nan"))
    def test_missing_srt(self):
        self.srt.unlink()
        self.assertEqual(measure(self.video,metadata(),Rules()).status,"WARN")
        self.assertEqual(measure(self.video,metadata(),Rules(require_srt=True)).status,"FAIL")
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg unavailable")
    def test_real_video_and_cli(self):
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-f","lavfi","-i",
                        "color=c=blue:size=108x192:rate=30","-f","lavfi","-i","anullsrc=r=48000:cl=stereo",
                        "-t","2.2","-c:v","libx264","-c:a","aac",str(self.video)], check=True)
        args=[sys.executable,"-m","shortscheck",str(self.video),"--min-seconds","1","--min-width","108","--min-height","192","--require-srt"]
        dest=self.root/"report.json"
        csv=self.root/"report.csv"
        p=subprocess.run(args+["--json",str(dest),"--csv",str(csv)],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertEqual(json.loads(dest.read_text())[0]["status"],"PASS")
        self.assertIn("PASS",csv.read_text(encoding="utf-8-sig"))
        default=subprocess.run([sys.executable,"-m","shortscheck",str(self.video)],capture_output=True,text=True)
        self.assertEqual(default.returncode,1)

if __name__=="__main__":
    unittest.main()
