"""Select music fields from yt-dlp and write verified, portable MP3 tags."""
import re
import shutil
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

from mutagen import id3
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, field_validator

FRAMES = {
    "title": id3.TIT2, "artist": id3.TPE1, "album": id3.TALB,
    "album_artist": id3.TPE2, "genre": id3.TCON, "year": id3.TDRC,
    "track": id3.TRCK, "disc": id3.TPOS,
}
PRESENTATION = re.compile(
    r"\s*[\[(]\s*(?:official (?:music video|audio|video|visualizer)|lyrics?|lyric video|visualizer)\s*[\])]\s*$", re.I)
VERSION = re.compile(r"^(?:remix|live|acoustic|instrumental|demo|unreleased|slowed|sped up|extended|remaster(?:ed)?|clean|explicit|prod\.?|ft\.?|feat\.?)(?:\s|$)", re.I)
MAX_IMAGE = 4 * 1024 * 1024


def clean(value):
    if isinstance(value, list):
        value = ", ".join(filter(None, (clean(v) for v in value[:20] if isinstance(v, str))))
    if type(value) not in (str, int):
        return ""
    return re.sub(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\u202a-\u202e\u2066-\u2069]", " ", str(value)[:300]).strip()


class Edits(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=300)
    title: str = ""
    artist: str = ""
    album: str = ""
    album_artist: str = ""
    genre: str = ""
    year: str = Field("", pattern=r"^(?:[1-9][0-9]{3})?$")
    track: str = Field("", pattern=r"^(?:[1-9][0-9]{0,3})?$")
    disc: str = Field("", pattern=r"^(?:[1-9][0-9]{0,3})?$")

    @field_validator("*")
    @classmethod
    def sanitize(cls, value):
        return clean(value)


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    embed: bool = True
    artwork: bool = True
    cleanup: bool = True
    edits: Edits = Field(default_factory=Edits)


def extract(info, cleanup=True):
    """Return displayable tags plus the fields inferred from the video title."""
    track = clean(info.get("track"))
    title = track
    artist = clean(info.get("artists")) or clean(info.get("artist"))
    music_context = bool(track or artist or clean(info.get("album")))
    featured = clean(info.get("featured_artists")) or clean(info.get("featured_artist"))
    if featured and artist and featured.casefold() not in artist.casefold():
        artist = clean(f"{artist} feat. {featured}")
    inferred = []
    raw = clean(info.get("title"))
    if not title:
        inferred.append("title")
        title = raw
        if cleanup:
            while (shorter := PRESENTATION.sub("", title).strip()) and shorter != title:
                title = shorter
    parts = re.split(r"\s+[-–—]\s+", raw if track else title)
    if len(parts) == 2:
        left, right = parts
        # Require a short credit and a single separator. Leave ambiguous headings intact.
        if (left and right and len(left.split()) <= 6 and len(left) <= 80
                and not VERSION.match(right.strip("([)]"))
                and not re.search(r"[:|?!]|^(?:how to|episode|part|chapter|tutorial|vlog|review|news|lesson|week|day|\d+)\b", left, re.I)
                and (not artist or artist.casefold() == left.casefold())
                and (not track or PRESENTATION.sub("", right).casefold() == title.casefold())):
            if not artist:
                artist = left
                inferred.append("artist")
            if "title" in inferred:
                title = right

    # YouTube premieres also have release dates. Require music context.
    date = ""
    source_date = clean(info.get("release_date")).replace("-", "")
    if music_context and re.fullmatch(r"[0-9]{8}", source_date) and not info.get("release_timestamp"):
        try:
            date = datetime.strptime(source_date, "%Y%m%d").date().isoformat()
        except ValueError:
            pass
    year = date[:4] or clean(info.get("release_year"))
    derived_from_video = not date and (year == source_date[:4] or (not source_date and info.get("release_timestamp")))
    if derived_from_video or not re.fullmatch(r"[1-9][0-9]{3}", year):
        year = ""

    def number(key):
        value = clean(info.get(key))
        return str(int(value)) if re.fullmatch(r"[0-9]{1,4}", value) and int(value) else ""

    tags = dict(title=title, artist=artist, album=clean(info.get("album")),
                album_artist=clean(info.get("album_artists")) or clean(info.get("album_artist")),
                genre=clean(info.get("genres")) or clean(info.get("genre")), year=year,
                track=number("track_number"), disc=number("disc_number"))
    return tags, [key for key in inferred if tags[key]], date


def thumbnails(url, info):
    # Only construct links from a validated YouTube ID. Never follow a supplied URL.
    video_id = url[-11:]
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        candidates = [f"https://i.ytimg.com/vi/{video_id}/{size}.jpg"
                      for size in ("maxresdefault", "sddefault", "hqdefault")]
        selected = clean(info.get("thumbnail")).split("?")[0]
        if selected in candidates:
            return list(dict.fromkeys([selected, candidates[-1]]))
        return [candidates[0], candidates[-1]]
    return []


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def jpeg(data):
    if len(data) > MAX_IMAGE:
        raise ValueError("Oversized image")
    with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
        if min(image.size) < 64 or max(image.size) > 4096 or image.width * image.height > 10_000_000 or getattr(image, "is_animated", False):
            raise ValueError("Invalid dimensions")
        image.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.convert("RGB").save(output, "JPEG", quality=88)
        if output.tell() > 1024 * 1024:
            raise ValueError("Oversized cover")
        return output.getvalue()


def cover(url, info):
    opener = build_opener(NoRedirect)
    for candidate in thumbnails(url, info):
        try:
            with opener.open(candidate, timeout=4) as response:
                if (response.status == 200 and response.headers.get_content_type() in {"image/jpeg", "image/png", "image/webp"}
                        and int(response.headers.get("Content-Length", 0)) <= MAX_IMAGE):
                    return jpeg(response.read(MAX_IMAGE + 1))
        except Exception:
            continue
    return None


def write_verified(path: Path, values, picture):
    """Replace only after reading back the staged ID3v2.3 file."""
    staged = path.with_suffix(".tagging")
    try:
        shutil.copyfile(path, staged)
        tags = id3.ID3()
        for key, value in values.items():
            if value:
                tags.add(FRAMES[key](encoding=1, text=[value]))
        if picture:
            tags.add(id3.APIC(encoding=0, mime="image/jpeg", type=3, desc="", data=picture))
        id3.delete(staged)
        if tags:
            tags.save(staged, v2_version=3, v1=0)
        try:
            actual = id3.ID3(staged)
        except id3.ID3NoHeaderError:
            actual = id3.ID3()
        for key, frame in FRAMES.items():
            if str(actual.get(frame.__name__, "")) != values.get(key, ""):
                raise ValueError("Tag mismatch")
        if [item.data for item in actual.getall("APIC")] != ([picture] if picture else []):
            raise ValueError("Cover mismatch")
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def finish(path, url, info, options):
    if not options.embed:
        write_verified(path, {}, None)
        return "Metadata disabled"
    tags, _, date = extract(info, options.cleanup)
    edits = options.edits.model_dump(exclude_unset=True)
    tags.update(edits)
    if date and tags["year"] == date[:4]:
        tags["year"] = date
    picture = cover(url, info) if options.artwork else None
    try:
        write_verified(path, tags, picture)
    except Exception:
        if not picture:
            raise
        picture = None
        write_verified(path, tags, None)
    message = "Tags verified" if any(tags.values()) else "No text tags"
    if options.artwork:
        message += " · Artwork verified" if picture else " · Thumbnail unavailable"
    return message
