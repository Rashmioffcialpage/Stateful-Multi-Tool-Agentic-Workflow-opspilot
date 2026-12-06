from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool


class ExecutionSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    planner: Literal["fixed", "gemini"] = "fixed"
    enable_followup: StrictBool = False


def resolve_settings(state, use_llm=False, enable_followup=False):
    saved = state.get("execution_settings")
    if saved is not None:
        return ExecutionSettings.model_validate(saved)

    # Compatibility fallback for older checkpoints without saved settings.
    return ExecutionSettings(
        planner="gemini" if use_llm else "fixed",
        enable_followup=enable_followup,
    )
