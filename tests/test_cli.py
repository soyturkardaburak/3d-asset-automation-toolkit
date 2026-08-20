from assetkit.cli import main


def test_cli_version(capsys):
    raised = False
    try:
        main(["--version"])
    except SystemExit as exc:
        raised = True
        assert exc.code == 0
    assert raised
    assert "assetkit" in capsys.readouterr().out.lower()


def test_cli_dry_run_demo(tmp_path):
    code = main(
        [
            "process",
            "--demo",
            "--dry-run",
            "-i",
            str(tmp_path / "inbox"),
            "-o",
            str(tmp_path / "out"),
            "--engine",
            "unity",
        ]
    )
    assert code == 0
