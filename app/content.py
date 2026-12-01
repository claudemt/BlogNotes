from __future__ import annotations
import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif", ".gif"}
IMAGE_RE = re.compile(r"^(\d+)\.(png|jpg|jpeg|webp|bmp|tif|tiff|heic|heif|gif)$", re.IGNORECASE)
HASHTAG_RE = re.compile(r"(?<!\S)#[^\s#]+")

def unique_folder_name(root: Path, *, tag: str = "") -> str:
    base = time.strftime("%Y%m%d%H%M%S")
    stems = [base] if not tag else [base, f"{base}-{tag}"]
    for stem in stems:
        if not (root / stem).exists():
            return stem
    count = 1
    while (root / f"{stems[-1]}-{count}").exists():
        count += 1
    return f"{stems[-1]}-{count}"

@dataclass(frozen=True)
class NoteSource:
    slug: str
    title: str
    body: str
    images: tuple[Path, ...]
    modified_at: float
    fingerprint: str
    issues: tuple[str, ...]

    @property
    def tags(self) -> list[str]:
        last = self.body.strip().splitlines()[-1] if self.body.strip() else ""
        matches = HASHTAG_RE.findall(last)
        return [s.lstrip("#") for s in matches] if matches and HASHTAG_RE.sub("", last).strip() == "" else []

    @property
    def publish_body(self) -> str:
        lines = self.body.split("\n", 1)
        return lines[1].lstrip("\n") if len(lines) > 1 else ""

def split_title_line(body: str) -> tuple[str, str]:
    if not body:
        return "", body
    first = body.split("\n", 1)[0].strip()
    return first, body

def load_note(folder: Path) -> NoteSource:
    issues = []
    txt = folder / "文案.txt"
    try:
        body = txt.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    except UnicodeError:
        body = ""
        issues.append("文案.txt 必须为 UTF-8 编码")
    except OSError:
        body = ""
        issues.append("缺少文案.txt")
    if not body.strip():
        issues.append("正文不能为空")
    title, body = split_title_line(body)
    if not title:
        issues.append("缺少标题：文案首行请直接写标题")
    images_by_index: dict[int, list[Path]] = {}
    for p in folder.iterdir():
        if not p.is_file() or p.is_symlink():
            continue
        match = IMAGE_RE.fullmatch(p.name)
        if match:
            images_by_index.setdefault(int(match.group(1)), []).append(p)
        elif p.suffix.lower() in IMAGE_EXTS:
            issues.append(f"图片文件名必须采用数字编号：{p.name}")
    for idx, files in images_by_index.items():
        if len(files) > 1:
            issues.append(f"图片编号 {idx:02d} 重复（多个格式或不同零前缀）")
    indices = sorted(images_by_index)
    if not indices:
        issues.append("至少需要一张图片")
    if indices and indices != list(range(1, len(indices) + 1)):
        issues.append("图片编号必须从 01 起连续排列，不能跳号")
    images = tuple(sorted((files[0] for _, files in sorted(images_by_index.items())), key=lambda x: int(IMAGE_RE.fullmatch(x.name).group(1))))
    h = hashlib.sha256()
    h.update(folder.name.encode("utf-8"))
    h.update(body.encode("utf-8"))
    modified_at = txt.stat().st_mtime if txt.exists() else folder.stat().st_mtime
    for p in images:
        st = p.stat()
        modified_at = max(modified_at, st.st_mtime)
        h.update(f"{p.name}\0{st.st_size}\0{st.st_mtime_ns}".encode("utf-8"))
    return NoteSource(folder.name, title, body, images, modified_at, h.hexdigest(), tuple(issues))

def scan(content_root: Path) -> list[NoteSource]:
    if not content_root.is_dir():
        return []
    notes = []
    for p in sorted(content_root.iterdir(), key=lambda x: x.name.casefold()):
        if p.is_dir() and not p.is_symlink() and not p.name.startswith("."):
            notes.append(load_note(p))
    return notes
