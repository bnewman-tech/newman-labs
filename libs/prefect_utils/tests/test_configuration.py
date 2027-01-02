"""Managed Prefect configuration tests."""

from pathlib import Path
from shlex import split

import prefect
import yaml

from libs.prefect_utils.deployments.functions import PREFECT_MANAGED_IMAGE


def test_prod_runtime_uses_versioned_managed_artifacts() -> None:
    """Managed bootstrap uses the exact provider-supported runtime contract."""
    configuration_path = Path(__file__).resolve().parents[3] / "prefect.yaml"
    configuration = yaml.safe_load(configuration_path.read_text())

    assert configuration["prefect-version"] == prefect.__version__
    clone_configuration = configuration["pull"][0]["prefect.deployments.steps.git_clone"]
    assert clone_configuration == {
        "id": "git-clone",
        "repository": "https://github.com/bnewman-tech/newman-labs.git",
        "commit_sha": "{{ $GITHUB_SHA }}",
    }

    deployments = configuration["deployments"]
    images = {deployment["work_pool"]["job_variables"]["image"] for deployment in deployments}
    assert images == {PREFECT_MANAGED_IMAGE}
    assert PREFECT_MANAGED_IMAGE == "prefecthq/prefect-client:3-python3.13"
    assert {deployment["version"] for deployment in deployments} == {"{{ $GITHUB_SHA }}"}
    invoice_deployments = [deployment for deployment in deployments if deployment["name"].startswith("invoice-")]
    assert [deployment["name"] for deployment in invoice_deployments] == ["invoice-extraction-prod"]
    invoice_deployment = invoice_deployments[0]
    assert invoice_deployment["parameters"] == {"environment": "prod"}
    assert invoice_deployment["concurrency_limit"] == {
        "limit": 2,
        "collision_strategy": "CANCEL_NEW",
        "grace_period_seconds": 300,
    }

    for deployment in deployments:
        clone, install = deployment.get("pull", configuration["pull"])
        assert clone == configuration["pull"][0]
        script = install["prefect.deployments.steps.run_shell_script"]["script"]
        export, install_args = map(split, script.splitlines())
        assert export[:2] == ["uv", "export"]
        assert {"--quiet", "--locked", "--no-dev", "--no-emit-project"} <= set(export)
        assert install_args[:3] == ["uv", "pip", "install"]
        assert {"--quiet", "--system"} <= set(install_args)
        assert install_args[install_args.index("--requirements") + 1] == export[export.index("--output-file") + 1]
        if deployment == invoice_deployment:
            assert export[export.index("--group") + 1] == "documents"
            assert install_args[install_args.index("--torch-backend") + 1] == "cpu"
        else:
            assert "--group" not in export
