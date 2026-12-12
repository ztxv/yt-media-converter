import json
import os
import subprocess
import sys
import tempfile
import unittest
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from pydantic import ValidationError
from main import DownloadRequest, Job, command_for, preview, run_job
from music import MAX_IMAGE, Options, cover, extract, finish, jpeg

URL = "https://www.youtube.com/watch?v=abcdefghijk"
INFO = dict(title="Video", track="Cœur 東京", artists=["O'Neil", "Zoë"], album="Été",
            album_artist="Various", genres=["Jazz"], release_date="20240302",
            track_number=4, disc_number=1, duration=42)


def image():
    stream = BytesIO()
    Image.new("RGB", (1600, 900), "navy").save(stream, "PNG")
    return jpeg(stream.getvalue())


class MusicTests(unittest.TestCase):
    def test_preview(self):
        with patch("main.subprocess.run") as run:
            run.return_value.stdout = json.dumps(INFO)
            result = preview(DownloadRequest(url=URL))
        self.assertEqual(result["tags"], dict(title="Cœur 東京", artist="O'Neil, Zoë", album="Été",
                                             album_artist="Various", genre="Jazz", year="2024", track="4", disc="1"))
        self.assertEqual(result["duration"], 42)
        self.assertEqual(result["release_date"], "2024-03-02")
        self.assertEqual(result["inferred"], [])
        self.assertIn("--simulate", run.call_args.args[0])

    def test_generic(self):
        self.assertFalse(any(extract({})[0].values()))
        for title in ["How to bake - Part 1", "A-B", "News - Today - Part 2", "Song - Live"]:
            tags, _, _ = extract(dict(title=title, uploader="X", channel="Y", playlist="Z", upload_date="20200101"))
            self.assertEqual({k: v for k, v in tags.items() if v}, {"title": title})

    def test_premiere_is_not_a_recording_date(self):
        info = dict(title="News - Today", release_timestamp=1721441234, release_date="20240720", release_year=2024)
        tags, _, date = extract(info)
        self.assertFalse(tags["artist"] or tags["year"] or date)

    def test_fallback(self):
        for version in ["Remix", "Live", "Acoustic", "Instrumental", "Demo", "Unreleased", "Slowed",
                        "Sped up", "Extended", "Remastered", "Clean", "Explicit", "Prod. É"]:
            recording = f"星 ft. Léo ({version})"
            source = {"title": f"Björk - {recording} [Official Music Video]"}
            tags, inferred, _ = extract(source)
            self.assertEqual((tags["artist"], tags["title"]), ("Björk", recording))
            self.assertEqual(inferred, ["title", "artist"])
            self.assertTrue(extract(source, False)[0]["title"].endswith("[Official Music Video]"))
        for suffix in ["(Official Audio)", "(Lyrics)", "(Visualizer)"]:
            self.assertEqual(extract({"title": "A - B " + suffix})[0]["title"], "B")
        self.assertEqual(extract(dict(artist="A", featured_artists=["B"]))[0]["artist"], "A feat. B")

    def test_validation(self):
        for edits in [dict(year="20"), dict(track="-1"), dict(album="a"*301), dict(url="file:///secret")]:
            with self.assertRaises(ValidationError):
                Options(edits=edits)
        self.assertEqual(Options(edits={"artist": "A\x00B"}).edits.artist, "A B")

    def test_images(self):
        for data in [b"not an image", b"x" * (MAX_IMAGE + 1)]:
            with self.assertRaises((ValueError, OSError)):
                jpeg(data)
        self.assertEqual(Image.open(BytesIO(image())).size, (1000, 563))
        with patch("music.build_opener") as make:
            make.return_value.open.side_effect = OSError()
            self.assertIsNone(cover(URL, {"thumbnail": "http://localhost/private"}))
            self.assertEqual(make.return_value.open.call_count, 2)
            for call in make.return_value.open.call_args_list:
                self.assertTrue(call.args[0].startswith("https://i.ytimg.com/vi/abcdefghijk/"))


class AudioTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "media.mp3"
        self.tool = lambda name: str(Path(os.getenv("YOURIP_FFMPEG_DIR", "")) / name)
        subprocess.run([self.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=duration=1",
                        "-b:a", "192k", "-metadata", "title=Old", str(self.path)], check=True)

    def probe(self):
        return json.loads(subprocess.check_output([self.tool("ffprobe"), "-v", "error", "-show_format",
                                                   "-show_streams", "-of", "json", str(self.path)]))

    def audio(self):
        return subprocess.check_output([self.tool("ffmpeg"), "-v", "error", "-i", str(self.path),
                                        "-map", "0:a", "-c", "copy", "-f", "hash", "-"])

    def test_real_downloader_with_local_fixture(self):
        # Exercise the real yt-dlp -> FFmpeg -> info.json path without contacting YouTube.
        fixture = self.path.with_name("tone.wav")
        subprocess.run([self.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
                        "sine=duration=1", str(fixture)], check=True)
        self.path.unlink()

        class Tone(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(fixture.stat().st_size))
                self.end_headers()
                self.wfile.write(fixture.read_bytes())

        with HTTPServer(("127.0.0.1", 0), Tone) as server:
            source = dict(INFO, id="abcdefghijk", extractor="fixture", extractor_key="Fixture",
                          url=f"http://127.0.0.1:{server.server_port}/tone.wav", ext="wav", vcodec="none")
            metadata = fixture.with_suffix(".json")
            metadata.write_text(json.dumps(source))
            job = Job(URL, "mp3", "high", "balanced", self.path.parent, music=Options(artwork=False))
            args = command_for(job)[:-2] + ["--proxy", "", "--load-info-json", str(metadata)]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch("main.command_for", return_value=args):
                    run_job(job)
            finally:
                server.shutdown()
        self.assertEqual(job.result, "Tags verified", job.error)
        result = self.probe()
        self.assertEqual(result["format"]["tags"]["artist"], "O'Neil, Zoë")
        self.assertEqual(result["streams"][0]["codec_name"], "mp3")
        self.assertEqual(result["streams"][0]["bit_rate"], "192000")

    def test_job_and_art(self):
        before = self.audio()
        self.path.with_suffix(".info.json").write_text(json.dumps(INFO))
        job = Job(URL, "mp3", "high", "balanced", self.path.parent)
        with patch("main.subprocess.Popen") as process, patch("music.cover", return_value=image()):
            process.return_value.wait.return_value = 0
            run_job(job)
        self.assertEqual(job.result, "Tags verified · Artwork verified")
        self.path = self.path.rename(self.path.with_name("renamed.mp3"))
        probe = self.probe()
        tags = probe["format"]["tags"]
        for key, value in dict(title="Cœur 東京", artist="O'Neil, Zoë", album="Été", album_artist="Various",
                               genre="Jazz", track="4", disc="1").items():
            self.assertEqual(tags[key], value)
        self.assertTrue(tags["date"].startswith("2024"))
        self.assertTrue(any(s["disposition"]["attached_pic"] and s["codec_name"] == "mjpeg" for s in probe["streams"]))
        self.assertEqual(before, self.audio())

    def test_edits_and_disabled(self):
        with patch("music.cover") as fetch:
            finish(self.path, URL, INFO, Options(artwork=False, edits={"artist": "R&B", "album": "", "year": "2021"}))
            probe = self.probe()
            tags = probe["format"]["tags"]
            self.assertEqual(tags["artist"], "R&B")
            self.assertEqual(tags["title"], INFO["track"])
            self.assertEqual(tags["date"], "2021")
            self.assertNotIn("album", tags)
            self.assertEqual(len(probe["streams"]), 1)
            finish(self.path, URL, INFO, Options(embed=False))
            self.assertFalse(self.probe()["format"].get("tags"))
            fetch.assert_not_called()

    def test_verification_failure_preserves_conversion(self):
        before = self.path.read_bytes()
        with patch("music.id3.ID3.save"), self.assertRaises(ValueError):
            finish(self.path, URL, INFO, Options(artwork=False))
        self.assertEqual(before, self.path.read_bytes())
        self.assertFalse(self.path.with_suffix(".tagging").exists())

    def test_missing_picture(self):
        with patch("music.cover", return_value=None):
            status = finish(self.path, URL, {"title": "A - B (Lyrics)"}, Options())
        self.assertIn("unavailable", status)
        self.assertEqual(self.probe()["format"]["tags"]["title"], "B")
        self.assertFalse(self.path.with_suffix(".tagging").exists())
