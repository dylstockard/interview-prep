from interview_prep.intake import gather_materials, read_file


def test_read_text_and_markdown(tmp_path):
    txt = tmp_path / "resume.txt"
    txt.write_text("Python engineer, 5 years.", encoding="utf-8")
    md = tmp_path / "notes.md"
    md.write_text("# Portfolio\nBuilt things.", encoding="utf-8")
    assert "Python engineer" in read_file(txt)
    assert "Portfolio" in read_file(md)


def test_gather_materials_labels_and_handles_missing(tmp_path):
    a = tmp_path / "a.txt"
    a.write_text("alpha", encoding="utf-8")
    missing = tmp_path / "nope.pdf"
    blob = gather_materials([a, missing])
    assert "--- a.txt ---" in blob
    assert "alpha" in blob
    assert "could not read" in blob  # missing file noted, not fatal
