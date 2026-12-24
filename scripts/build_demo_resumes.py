"""Rebuild the sample tailored resumes used by the dashboard's demo mode (dashboard/demo/resumes/).

Every decision below only picks keys from the sample master resume (profile/master_resume.tex), so the same
validation gate as a real run applies. Needs tectonic for PDFs; without it only .tex files are written.
Run from the repo root: uv run python scripts/build_demo_resumes.py
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.build import build_one  # noqa: E402
from pipeline.config import load_prefs  # noqa: E402
from pipeline.resume_lib import load_library  # noqa: E402

OUT = ROOT / "dashboard" / "demo" / "resumes"
SKILLS_AI = ["AI & ML", ["Claude API", "Claude Code", "RAG", "Vector Embeddings", "scikit-learn", "LightGBM", "pandas"]]
SKILLS_ENG = ["Deployment, DevOps & Testing", ["Docker", "AWS (ECS, S3)", "GitHub Actions", "Redis", "FastAPI", "React", "Next.js", "Playwright", "pytest"]]
SKILLS_LANG = ["Programming Languages", ["Python", "TypeScript", "JavaScript", "SQL (PostgreSQL & SQLite)"]]
SKILLS_DATA = ["Data & Visualization", ["dbt", "Metabase", "NumPy", "Matplotlib", "Jupyter"]]

DECISIONS = {
    "01_acme_robotics": {"experience": {"lumen": ["lumen.1", "lumen.2", "lumen.7", "lumen.8"], "harborview": ["harborview.1", "harborview.4"], "brightleaf": []},
                         "projects": {"transit": ["transit.1", "transit.2"], "recipe": []}, "skills": [SKILLS_LANG, SKILLS_ENG]},
    "02_fabrikam_health": {"experience": {"lumen": ["lumen.4", "lumen.5", "lumen.1"], "harborview": ["harborview.3"], "brightleaf": []},
                           "projects": {"recipe": ["recipe.1", "recipe.2", "recipe.3"], "transit": []}, "skills": [SKILLS_LANG, SKILLS_AI]},
    "03_contoso_cloud": {"experience": {"lumen": ["lumen.3", "lumen.1", "lumen.6"], "harborview": [], "brightleaf": ["brightleaf.1", "brightleaf.3"]},
                         "projects": {"transit": ["transit.1", "transit.2"], "recipe": []}, "skills": [SKILLS_LANG, SKILLS_ENG]},
    "04_northwind_traders": {"experience": {"lumen": ["lumen.7", "lumen.6", "lumen.2"], "harborview": ["harborview.1", "harborview.2", "harborview.4"], "brightleaf": []},
                             "projects": {"transit": ["transit.1", "transit.3"], "recipe": []}, "skills": [SKILLS_LANG, SKILLS_DATA]},
    "05_globex_analytics": {"experience": {"lumen": ["lumen.1", "lumen.5"], "harborview": ["harborview.3", "harborview.1"], "brightleaf": []},
                            "projects": {"transit": ["transit.1", "transit.3", "transit.4"], "recipe": []}, "skills": [SKILLS_LANG, SKILLS_AI]},
    "06_initech_labs": {"experience": {"lumen": ["lumen.4", "lumen.5", "lumen.3"], "harborview": [], "brightleaf": []},
                        "projects": {"recipe": ["recipe.1", "recipe.2"], "transit": []}, "skills": [SKILLS_LANG, SKILLS_AI]},
    "13_acme_robotics": {"experience": {"lumen": ["lumen.5", "lumen.2"], "harborview": ["harborview.3", "harborview.2"], "brightleaf": []},
                         "projects": {"transit": ["transit.1", "transit.3"], "recipe": []}, "skills": [SKILLS_LANG, SKILLS_DATA, SKILLS_AI]},
}


def main() -> None:
    lib, prefs = load_library(), load_prefs()
    if OUT.exists():
        shutil.rmtree(OUT)
    for folder, d in DECISIONS.items():
        d = {**d, "coursework": ["Data Structures and Algorithms", "Database Systems"], "leadership": None, "cover_letter": None}
        name = "Alex_Rivera_Resume_" + folder.split("_", 1)[1]
        r = build_one(d, lib, prefs, OUT / folder, name)
        print(folder, "pdf" if r["compiled"] else "tex only", r["pages"], r["trims"])


if __name__ == "__main__":
    main()
