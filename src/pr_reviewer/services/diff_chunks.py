import re

FILE_BOUNDARY = re.compile(r"(?=^diff --git )", re.MULTILINE)


def split_diff(diff: str, max_chunk_chars: int) -> list[str]:
    if max_chunk_chars < 256:
        raise ValueError("max_chunk_chars must be at least 256.")

    sections = [section for section in FILE_BOUNDARY.split(diff) if section]
    chunks: list[str] = []
    for section in sections:
        chunks.extend(_split_file_section(section, max_chunk_chars))
    return chunks


def _split_file_section(section: str, limit: int) -> list[str]:
    if len(section) <= limit:
        return [section]

    lines = section.splitlines(keepends=True)
    first_hunk = next(
        (index for index, line in enumerate(lines) if line.startswith("@@ ")),
        len(lines),
    )
    file_header = "".join(lines[:first_hunk])
    if len(file_header) >= limit:
        return _split_plain_text(section, limit)

    hunks: list[list[str]] = []
    for line in lines[first_hunk:]:
        if line.startswith("@@ ") or not hunks:
            hunks.append([])
        hunks[-1].append(line)

    if not hunks:
        return _split_plain_text(section, limit)

    chunks: list[str] = []
    current_hunks: list[str] = []
    current_size = len(file_header)

    def flush() -> None:
        nonlocal current_hunks, current_size
        if current_hunks:
            chunks.append(file_header + "".join(current_hunks))
            current_hunks = []
            current_size = len(file_header)

    for hunk in hunks:
        hunk_text = "".join(hunk)
        if len(file_header) + len(hunk_text) > limit:
            flush()
            chunks.extend(_split_large_hunk(file_header, hunk, limit))
        elif current_hunks and current_size + len(hunk_text) > limit:
            flush()
            current_hunks.append(hunk_text)
            current_size += len(hunk_text)
        else:
            current_hunks.append(hunk_text)
            current_size += len(hunk_text)

    flush()
    return chunks


def _split_large_hunk(file_header: str, hunk: list[str], limit: int) -> list[str]:
    hunk_header = hunk[0]
    prefix_size = len(file_header) + len(hunk_header)
    if prefix_size >= limit:
        return _split_plain_text(file_header + "".join(hunk), limit)

    body_limit = limit - prefix_size
    body_lines = hunk[1:]
    chunks: list[str] = []
    current_lines: list[str] = []
    current_size = 0

    def flush() -> None:
        nonlocal current_lines, current_size
        if current_lines:
            chunks.append(file_header + hunk_header + "".join(current_lines))
            current_lines = []
            current_size = 0

    for line in body_lines:
        if len(line) > body_limit:
            flush()
            chunks.extend(
                file_header + hunk_header + part for part in _split_plain_text(line, body_limit)
            )
        elif current_lines and current_size + len(line) > body_limit:
            flush()
            current_lines.append(line)
            current_size = len(line)
        else:
            current_lines.append(line)
            current_size += len(line)

    flush()
    if not chunks:
        chunks.append(file_header + hunk_header)
    return chunks


def _split_plain_text(text: str, limit: int) -> list[str]:
    pieces: list[str] = []
    current: list[str] = []
    current_size = 0

    for line in text.splitlines(keepends=True):
        if len(line) > limit:
            if current:
                pieces.append("".join(current))
                current = []
                current_size = 0
            pieces.extend(line[index : index + limit] for index in range(0, len(line), limit))
        elif current and current_size + len(line) > limit:
            pieces.append("".join(current))
            current = [line]
            current_size = len(line)
        else:
            current.append(line)
            current_size += len(line)

    if current:
        pieces.append("".join(current))
    return pieces
