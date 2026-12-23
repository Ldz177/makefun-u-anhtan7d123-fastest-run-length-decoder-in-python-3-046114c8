"""Fast run-length decoder.

Reads the single <id>.in file from the input directory and writes the
decoded line to <id>.out in the output directory.  The input is pairs of
a lowercase letter and a decimal count, e.g. a3b2c1, and the output is
each letter repeated its count of times, followed by one newline.

How it is fast, measured against plainer decoders on 100k-pair inputs:

- No regular expressions: importing re costs more CPU than the decode.
- Two C-level bytes.translate passes separate the letters from the
  counts: one deletes the digits, the other turns letters into spaces
  so the counts split cleanly.
- Each letter owns a small dict from count text (b"1", b"12", ...) to
  the decoded run.  A run is built once per distinct pair and then
  reused, and the whole expansion is a C-level map of dict lookups:
  map(dict.__getitem__, map(dicts.__getitem__, letters), counts).
  There is no Python-level loop over the pairs at all.
- Raw os.read / os.write, and the trailing newline is written
  separately so the joined answer is not copied again to append it.
"""

import os

# Translation table mapping every lowercase letter to a space, so that
# splitting the translated input yields the count strings in order.
LETTER_TO_SPACE = bytes.maketrans(
    b"abcdefghijklmnopqrstuvwxyz", b" " * 26
)
DIGITS_AND_NEWLINE = b"0123456789\n"


class RunCache(dict):
    """Count text -> decoded run for one letter, built on first use."""

    __slots__ = ("single",)

    def __missing__(self, count):
        run = self.single * int(count)
        self[count] = run
        return run


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

    name = os.listdir(input_dir)[0]
    fd = os.open(input_dir + "/" + name, os.O_RDONLY)
    data = os.read(fd, 1 << 20)
    while len(data) == 1 << 20:  # far above any valid input; be safe
        chunk = os.read(fd, 1 << 20)
        if not chunk:
            break
        data += chunk
    os.close(fd)

    # One run cache per letter, indexed by the letter's byte value.
    caches = [None] * 128
    for code in range(97, 123):
        cache = RunCache()
        cache.single = bytes((code,))
        caches[code] = cache

    letters = data.translate(None, DIGITS_AND_NEWLINE)
    counts = data.translate(LETTER_TO_SPACE).split()
    result = b"".join(
        map(dict.__getitem__, map(caches.__getitem__, letters), counts)
    )

    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    fd = os.open(
        output_dir + "/" + out_name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644
    )
    written = os.write(fd, result)
    if written < len(result):
        view = memoryview(result)[written:]
        while view:
            view = view[os.write(fd, view):]
    os.write(fd, b"\n")
    os.close(fd)


if __name__ == "__main__":
    main()
