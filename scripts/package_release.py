"""Build the release from explicitly listed source files, independent of Git or local data."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "Commonspring_v0.6"
FILES = """
.gitattributes .gitignore offline/wheel_manifest.json README.md VISION.md CHANGELOG.md IMPLEMENTATION_STATUS.md VERIFICATION.md CODEX_HANDOFF.md
bootstrap.py run.py requirements.txt requirements-dev.txt requirements-browser.txt
docs/USER_GUIDE.md docs/SPECIFICATION.md docs/ARCHITECTURE.md docs/MIGRATIONS.md
docs/PERMISSIONS.md docs/SECURITY_AND_LIMITATIONS.md
commonspring/__init__.py commonspring/agreements.py commonspring/app.py commonspring/authority.py
commonspring/cases.py commonspring/community.py commonspring/db.py commonspring/demo.py
commonspring/domain.py commonspring/routes.py commonspring/schema.sql commonspring/migrations/002.sql
commonspring/schemas.py commonspring/security.py commonspring/services.py commonspring/simulation.py
commonspring/static/app.js commonspring/static/circle-tools.js commonspring/static/favicon.svg
commonspring/static/index.html commonspring/static/styles.css
scripts/backup.py scripts/package_release.py scripts/verify_release.py
tests/__init__.py tests/api_support.py tests/browser_smoke.py tests/browser_release.py
tests/support.py tests/fixtures/v1_records.sql tests/test_api.py tests/test_authority.py
tests/test_cases.py tests/test_fund.py tests/test_governance.py tests/test_migration.py
tests/test_release_api.py tests/test_simulation.py

docs/ASSESSOR_BRIEF.md docs/ASVS.md docs/COST_AND_SCALING.md docs/CUSTODY.md docs/INCIDENTS.md
docs/OPERATIONS.md docs/PROVIDER.md docs/READINESS.md docs/cost_inputs.json docs/benchmark_results.json
commonspring/billing.py commonspring/fixture_provider.py commonspring/governance.py commonspring/payments.py
commonspring/protection.py commonspring/provider.py commonspring/reconciliation.py commonspring/recovery.py
commonspring/release_api.py commonspring/worker.py commonspring/migrations/003.sql commonspring/static/workspace.js
scripts/benchmark.py scripts/cost_model.py scripts/recovery.py scripts/worker.py
tests/browser_finance.py tests/provider_fixture.py tests/test_account_governance_v3.py tests/test_operations_v3.py tests/test_payments_v3.py

commonspring/migrations/004a.sql commonspring/migrations/004b.sql commonspring/migrations/004c.sql
commonspring/terms.py commonspring/money.py commonspring/support.py commonspring/review.py commonspring/static/terms.js
scripts/benchmark_terms.py scripts/scenarios.py tests/browser_terms.py tests/test_terms.py tests/test_money.py
tests/test_support_v4.py tests/test_cost_v4.py docs/V0_3_TO_V0_5_CHANGE_MAP.md docs/TERMS.md docs/MONEY.md
docs/SCENARIOS.md docs/scenarios.json docs/PERFORMANCE.md docs/legacy_benchmark_v4.json docs/term_benchmark.json

IMPLEMENTATION_REPORT.md docs/RECOVERY.md docs/PILOT.md docs/legacy_benchmark_v5.json
commonspring/migrations/005a.sql commonspring/migrations/005b.sql commonspring/migrations/005c.sql
commonspring/batches.py commonspring/limits.py commonspring/cutover.py commonspring/operations.py commonspring/notices.py
deploy/Caddyfile deploy/commonspring.service deploy/commonspring-worker.service deploy/roles.example.json
scripts/sandbox_check.py scripts/pilot.py
tests/test_finance_v5.py tests/test_collective.py tests/test_recovery_v5.py tests/test_operations_v5.py
tests/fixtures/v4_agreement.sql

commonspring/fair.py commonspring/independent.py commonspring/participation.py commonspring/static/fair.js
commonspring/migrations/006a.sql commonspring/migrations/006b.sql commonspring/migrations/006c.sql
scripts/staff.py scripts/five_members.py tests/test_five_legacy.py tests/fair_fixture.py tests/test_fair_v6.py
tests/test_cutover_v6.py tests/test_independent_v6.py tests/test_participation_v6.py tests/test_provider_v6.py
tests/browser_fair.py tests/fixtures/v5_pending.sql docs/PRODUCT_DECISIONS_V0_4.md docs/five_members.json docs/DECISIONS_V0_6.md docs/ACCEPTANCE_V0_6.md
docs/Commonspring_v0.5_Software_Requirements_Specification.md docs/Commonspring_v0.5_Software_Requirements_Specification.docx
docs/Commonspring_v0.6_Software_Requirements_Specification.md docs/Commonspring_v0.6_Software_Requirements_Specification.docx
""".split()


def wheel_manifest():
    return json.loads((ROOT/"offline"/"wheel_manifest.json").read_text())["files"]


def release_wheels(wheelhouse=None):
    lock=wheel_manifest()
    directory=wheelhouse or ROOT/"offline"/"wheels"
    # An existing verified release can supply the same locked distributions for a local rebuild.
    previous=ROOT/(NAME+".zip")
    if not previous.is_file():
        previous=ROOT/"Commonspring_v0.5.zip"
    archive=ZipFile(previous) if not directory.is_dir() and previous.is_file() else None
    try:
        for name,expected in sorted(lock.items()):
            if Path(name).name!=name or not name.endswith(".whl"):
                raise ValueError("Unexpected offline package name")
            relative="offline/wheels/"+name
            data=archive.read(previous.stem+"/"+relative) if archive else (directory/name).read_bytes()
            if hashlib.sha256(data).hexdigest()!=expected:
                raise ValueError("Offline wheel differs from the pinned release manifest: "+name)
            yield relative,data
    finally:
        if archive:
            archive.close()


def member(archive,relative,data):
    info=ZipInfo(f"{NAME}/{relative}",(2026,12,30,0,0,0))
    info.external_attr=0o100644 << 16
    info.compress_type=ZIP_DEFLATED
    archive.writestr(info,data)


def build(wheelhouse=None):
    if len(set(FILES)) != len(FILES) or any(
            Path(f).is_absolute() or ".." in Path(f).parts or
            Path(f).suffix not in {".txt",".md",".docx",".json",".sql",".py",".service",".svg",".html",".css",".js"}
            and f not in {".gitignore",".gitattributes","deploy/Caddyfile"} for f in FILES):
        raise ValueError("Unsafe or duplicated release entry")
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        path=Path(temp)/(NAME+".zip")
        with ZipFile(path,"w",compression=ZIP_DEFLATED) as archive:
            for relative in sorted(FILES):
                source=ROOT/relative
                if source.resolve()!=source or not source.is_file():
                    raise ValueError("Expected regular source file: "+relative)
                member(archive,relative,source.read_bytes())
            for relative,data in release_wheels(wheelhouse):
                member(archive,relative,data)
        with ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError("Archive failed its CRC check")
        path.replace(ROOT/path.name)
    print(f"Packaged {len(FILES)} source/manifest files and {len(wheel_manifest())} offline wheels in {NAME}.zip")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheelhouse",type=Path,help="Directory of matching locked offline distributions.")
    build(parser.parse_args().wheelhouse)
