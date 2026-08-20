"""Command-line entry point. Host Python never imports `bpy`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from assetkit import __version__
from assetkit.blender_runner import blender_version, run_blender_job
from assetkit.catalog import write_catalog_outputs
from assetkit.config import DEFAULT_CONFIG_PATH, load_config
from assetkit.metadata import enrich_report
from assetkit.paths import find_blender

console = Console(legacy_windows=False)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        prog="assetkit",
        description="Batch-process 3D assets through Blender: import, name, LOD, optimize, preview, export.",
    )
    parser.add_argument("--version", action="version", version=f"assetkit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    process = sub.add_parser("process", help="Run the full asset pipeline in Blender")
    process.add_argument("-c", "--config", type=Path, help="YAML pipeline config")
    process.add_argument("-i", "--input", type=Path, help="Input folder (overrides config)")
    process.add_argument("-o", "--output", type=Path, help="Output folder (overrides config)")
    process.add_argument("--blender", type=Path, help="Path to blender executable")
    process.add_argument("--engine", choices=["unreal", "unity", "generic"], help="Engine preset")
    process.add_argument("--formats", help="Comma-separated export formats, e.g. fbx,glb")
    process.add_argument("--no-lods", action="store_true", help="Skip LOD generation")
    process.add_argument("--no-preview", action="store_true", help="Skip preview renders")
    process.add_argument("--no-ai", action="store_true", help="Skip AI/heuristic catalog tags")
    process.add_argument("--demo", action="store_true", help="Generate demo meshes and process them")
    process.add_argument("--dry-run", action="store_true", help="Print the job JSON and exit")

    catalog = sub.add_parser("catalog", help="Rebuild descriptions/tags from an existing report.json")
    catalog.add_argument("output", type=Path, help="Pipeline output directory containing report.json")
    catalog.add_argument("-c", "--config", type=Path, help="YAML pipeline config")
    catalog.add_argument("--no-ai", action="store_true")

    doctor = sub.add_parser("doctor", help="Check Blender and toolkit installation")
    doctor.add_argument("--blender", type=Path)

    init = sub.add_parser("init", help="Write a default config and inbox/output folders")
    init.add_argument("directory", nargs="?", type=Path, default=Path("."))
    init.add_argument("--engine", choices=["unreal", "unity", "generic"], default="unreal")

    args = parser.parse_args(argv)
    if args.command == "process":
        return cmd_process(args)
    if args.command == "catalog":
        return cmd_catalog(args)
    if args.command == "doctor":
        return cmd_doctor(args)
    if args.command == "init":
        return cmd_init(args)
    parser.print_help()
    return 1


def cmd_process(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.input:
        config.input_dir = str(args.input)
    if args.output:
        config.output_dir = str(args.output)
    if args.engine:
        config.engine_preset = args.engine
        config.naming.style = args.engine
    if args.formats:
        config.export.formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    if args.no_lods:
        config.steps.lods = False
    if args.no_preview:
        config.steps.preview = False
    if args.no_ai:
        config.ai.enabled = False

    input_dir = Path(config.input_dir).resolve()
    output_dir = Path(config.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    job = config.to_job_dict()
    job["input_dir"] = str(input_dir)
    job["output_dir"] = str(output_dir)
    job["demo"] = bool(args.demo)
    job["host_python"] = sys.executable

    if args.dry_run:
        console.print(Panel.fit("Job payload (dry run)", style="cyan"))
        console.print_json(data=job)
        return 0

    blender = find_blender(args.blender)
    if blender is None:
        console.print("[red]Blender not found.[/red] Install Blender or set BLENDER_PATH.")
        return 2

    console.print(
        Panel.fit(
            f"[bold]Assetkit[/bold]  {input_dir}  ->  {output_dir}\n"
            f"Blender: {blender}\n"
            f"Engine:  {config.engine_preset}    Formats: {', '.join(config.export.formats)}",
            style="cyan",
        )
    )

    result = run_blender_job(job, blender=blender, log=lambda line: console.print(line, highlight=False))
    report_path = output_dir / "report.json"
    if result.returncode != 0:
        console.print(f"[red]Blender exited with code {result.returncode}[/red]")
        if not report_path.exists():
            return result.returncode

    if not report_path.exists():
        console.print("[yellow]Pipeline finished but report.json was not written.[/yellow]")
        return 1

    report = json.loads(report_path.read_text(encoding="utf-8"))
    if config.ai.enabled:
        report = enrich_report(report, config.ai)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        write_catalog_outputs(output_dir, report, config.ai)

    _print_summary(report)
    return 0 if not report.get("errors") else 1


def cmd_catalog(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if args.no_ai:
        config.ai.enabled = False
    report_path = Path(args.output) / "report.json"
    if not report_path.exists():
        console.print(f"[red]Missing {report_path}[/red]")
        return 1
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report = enrich_report(report, config.ai)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_catalog_outputs(Path(args.output), report, config.ai)
    _print_summary(report)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    blender = find_blender(args.blender)
    table = Table(title="assetkit doctor")
    table.add_column("Check")
    table.add_column("Status")
    table.add_row("Toolkit version", __version__)
    table.add_row("Default config", str(DEFAULT_CONFIG_PATH if DEFAULT_CONFIG_PATH.exists() else "built-in defaults"))
    if blender:
        table.add_row("Blender path", str(blender))
        table.add_row("Blender version", blender_version(blender) or "unknown")
    else:
        table.add_row("Blender path", "[red]not found[/red]")
    api_key = bool(__import__("os").environ.get("OPENAI_API_KEY"))
    table.add_row("OPENAI_API_KEY", "set" if api_key else "missing (heuristic tags still work)")
    console.print(table)
    return 0 if blender else 2


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.directory).resolve()
    (root / "inbox").mkdir(parents=True, exist_ok=True)
    (root / "output").mkdir(parents=True, exist_ok=True)
    dest = root / "pipeline.yaml"
    src = DEFAULT_CONFIG_PATH
    if src.exists():
        text = src.read_text(encoding="utf-8")
        text = text.replace("engine_preset: unreal", f"engine_preset: {args.engine}")
        dest.write_text(text, encoding="utf-8")
    else:
        from assetkit.config import PipelineConfig, dump_config

        cfg = PipelineConfig()
        cfg.engine_preset = args.engine
        cfg.naming.style = args.engine
        dest.write_text(dump_config(cfg), encoding="utf-8")
    console.print(f"Wrote {dest}\nDrop source files into {root / 'inbox'} then run:\n  assetkit process -c {dest}")
    return 0


def _print_summary(report: dict) -> None:
    assets = report.get("assets") or []
    errors = report.get("errors") or []
    table = Table(title="Pipeline summary")
    table.add_column("Asset")
    table.add_column("Tris", justify="right")
    table.add_column("LODs", justify="right")
    table.add_column("Exports")
    for asset in assets:
        exports = asset.get("exports") or []
        table.add_row(
            str(asset.get("name", "?")),
            f"{asset.get('stats', {}).get('triangles', 0):,}",
            str(len(asset.get("lods") or [])),
            ", ".join(Path(p).suffix.lstrip(".") for p in exports) or "-",
        )
    console.print(table)
    console.print(f"[green]{len(assets)} asset(s)[/green]  [red]{len(errors)} error(s)[/red]")
    for err in errors:
        console.print(f"  [red]- {err.get('file')}: {err.get('error')}[/red]")


if __name__ == "__main__":
    raise SystemExit(main())
