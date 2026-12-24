from pipeline.resume_lib import load_library


def test_master_parses_all_sections():
    lib = load_library()
    assert set(lib.experience) == {"lumen", "harborview", "brightleaf"}
    assert set(lib.projects) == {"transit", "recipe"}
    assert set(lib.leadership) == {"osg_lead", "osg_mentor"}
    assert len(lib.experience["lumen"].bullets) == 8
    assert len(lib.experience["harborview"].bullets) == 4
    assert len(lib.leadership["osg_mentor"].bullets) == 3
    assert "Data Structures and Algorithms" in lib.coursework
    assert "Vector Embeddings" in lib.skills["AI & ML"]
    assert "SQL (PostgreSQL & SQLite)" in lib.skills["Programming Languages"]
    assert "Hackathon" in lib.certs


def test_no_fabricated_entries():
    lib = load_library()
    text = lib.describe().lower()
    assert "kubernetes" not in text          # profile/facts.md: never claim it
    assert "lightgbm" in text
