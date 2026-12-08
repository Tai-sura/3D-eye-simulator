"""Generate 3D GLB assets via the Tripo3D API v3 Python SDK."""

from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from tripo3d import TripoClient
from tripo3d.models import TaskStatus


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for Tripo3D asset generation."""
    parser = argparse.ArgumentParser(
        description="Generate 3D GLB models via Tripo3D API v3 (uses TRIPO_API_KEY from .env or environment)."
    )
    parser.add_argument(
        "--check-balance",
        action="store_true",
        help="Check Tripo3D account credit balance and exit without generating.",
    )
    parser.add_argument(
        "--mode",
        choices=("text", "image"),
        default="text",
        help="Generation mode: text-to-model or image-to-model.",
    )
    parser.add_argument("--prompt", type=str, help="Text prompt (required for --mode text).")
    parser.add_argument("--negative-prompt", type=str, default=None, help="Negative prompt for --mode text.")
    parser.add_argument("--image", type=Path, help="Input image path or URL (required for --mode image).")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("assets/raw/eye_tripo.glb"),
        help="Destination .glb file path (default: assets/raw/eye_tripo.glb).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="v3.1-20260211",
        help="Tripo model_version (default: v3.1-20260211).",
    )
    parser.add_argument("--face-limit", type=int, default=None, help="Optional target face count limit.")
    parser.add_argument(
        "--texture-quality",
        choices=("standard", "detailed"),
        default="standard",
        help="Texture quality tier (default: standard).",
    )
    parser.add_argument(
        "--geometry-quality",
        choices=("standard", "detailed"),
        default="standard",
        help="Geometry quality tier (default: standard).",
    )
    parser.add_argument("--quad", action="store_true", help="Request quad-dominant remeshing.")
    parser.add_argument("--no-pbr", action="store_true", help="Disable PBR map generation.")
    return parser.parse_args()


def resolve_api_key() -> str:
    """Load .env if present and return TRIPO_API_KEY, exiting cleanly if missing."""
    load_dotenv()
    api_key = os.getenv("TRIPO_API_KEY", "").strip()
    if not api_key or api_key == "tsk_your_tripo_api_key_here":
        print(
            "Error: TRIPO_API_KEY is not set. Copy .env.example to .env and add your Tripo API key, "
            "or set TRIPO_API_KEY in your environment.",
            file=sys.stderr,
        )
        sys.exit(2)
    return api_key


async def run_task(args: argparse.Namespace, api_key: str) -> int:
    """Execute balance check or 3D generation task via TripoClient."""
    async with TripoClient(api_key=api_key) as client:
        if args.check_balance:
            balance = await client.get_balance()
            print(f"Tripo3D Balance: {balance.balance} credits (frozen: {balance.frozen})")
            return 0

        if args.mode == "text":
            if not args.prompt:
                print("Error: --prompt is required when --mode text is selected.", file=sys.stderr)
                return 2
            print(f"Submitting text-to-model task (model={args.model})...")
            task_id = await client.text_to_model(
                prompt=args.prompt,
                negative_prompt=args.negative_prompt,
                model_version=args.model,
                face_limit=args.face_limit,
                texture=True,
                pbr=not args.no_pbr,
                texture_quality=args.texture_quality,
                geometry_quality=args.geometry_quality,
                quad=args.quad,
            )
        else:
            if not args.image:
                print("Error: --image is required when --mode image is selected.", file=sys.stderr)
                return 2
            print(f"Submitting image-to-model task for {args.image} (model={args.model})...")
            task_id = await client.image_to_model(
                image=args.image,
                model_version=args.model,
                face_limit=args.face_limit,
                texture=True,
                pbr=not args.no_pbr,
                texture_quality=args.texture_quality,
                geometry_quality=args.geometry_quality,
                quad=args.quad,
            )

        print(f"Task ID: {task_id} — waiting for completion...")
        task = await client.wait_for_task(task_id, verbose=True)
        if task.status != TaskStatus.SUCCESS:
            print(f"Task failed: status={task.status}, code={task.error_code}, msg={task.error_msg}", file=sys.stderr)
            return 1

        args.out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp_dir:
            downloaded = await client.download_task_models(task, tmp_dir)
            model_path = downloaded.get("model") or downloaded.get("pbr_model")
            if not model_path or not Path(model_path).exists():
                print(f"Error: No downloadable model returned in task output: {downloaded}", file=sys.stderr)
                return 1
            shutil.move(str(model_path), str(args.out))

        print(f"Saved model to: {args.out.resolve()}")
        if task.credits_consumed is not None:
            print(f"Credits consumed: {task.credits_consumed}")
        return 0


def main() -> None:
    """CLI entrypoint."""
    args = parse_args()
    api_key = resolve_api_key()
    raise SystemExit(asyncio.run(run_task(args, api_key)))


if __name__ == "__main__":
    main()
