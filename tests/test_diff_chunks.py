from pr_reviewer.services.diff_chunks import split_diff


def test_small_diff_is_returned_unchanged() -> None:
    diff = "diff --git a/app.py b/app.py\n@@ -1 +1 @@\n-old\n+new\n"

    assert split_diff(diff, 1_000) == [diff]


def test_large_diff_chunks_preserve_file_headers_and_respect_limit() -> None:
    first_file = (
        "diff --git a/first.py b/first.py\n"
        "index 111..222 100644\n"
        "--- a/first.py\n"
        "+++ b/first.py\n"
        "@@ -1,1 +1,1 @@\n" + "".join(f"+value_{index:03d} = '{'x' * 40}'\n" for index in range(12))
    )
    second_file = (
        "diff --git a/second.py b/second.py\n"
        "index 333..444 100644\n"
        "--- a/second.py\n"
        "+++ b/second.py\n"
        "@@ -1,1 +1,1 @@\n-old\n+new\n"
    )
    chunks = split_diff(first_file + second_file, 256)

    assert len(chunks) > 2
    assert all(len(chunk) <= 256 for chunk in chunks)
    assert all("diff --git " in chunk and "@@ " in chunk for chunk in chunks)
    assert any("second.py" in chunk for chunk in chunks)


def test_oversized_single_line_is_split_without_exceeding_limit() -> None:
    diff = (
        "diff --git a/large.py b/large.py\n"
        "--- a/large.py\n"
        "+++ b/large.py\n"
        "@@ -1 +1 @@\n+" + "x" * 1_000
    )

    chunks = split_diff(diff, 256)

    assert len(chunks) > 1
    assert all(len(chunk) <= 256 for chunk in chunks)


def test_chunk_limit_must_be_reasonable() -> None:
    try:
        split_diff("sample", 128)
    except ValueError as error:
        assert "at least 256" in str(error)
    else:
        raise AssertionError("Expected an invalid chunk limit to be rejected.")
