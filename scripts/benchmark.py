#!/usr/bin/env python
"""Deterministic benchmark and before/after preview rendering script."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np

# Ensure compVision root is in python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animevision.core.asset_loader import AssetLoader
from animevision.core.audio import AudioManager
from animevision.core.config_manager import ConfigManager
from animevision.core.events import EventBus
from animevision.powers import PowerContext, PowerRegistry
from animevision.renderer import EffectEngine, EffectManager, ParticleSystem
from animevision.renderer.post_fx_controller import PostFxController


def run_benchmark(
    preset_name: str,
    power_names: set[str] | None = None,
) -> dict[str, dict[str, float]]:
    print("\n==========================================")
    print(f" Running Benchmark: {preset_name.upper()} PRESET")
    print("==========================================")

    # Initialize configuration
    config = ConfigManager("config/default.yaml", "config/powers.yaml")
    # Dynamically override the preset
    config.config.effects.preset = preset_name

    # Re-apply the preset values
    from animevision.core.config_manager import _PRESETS
    if preset_name in _PRESETS:
        config.config.renderer.bloom_enabled = _PRESETS[preset_name]["renderer"].get("bloom_enabled", True)
        config.config.renderer.bloom_passes = _PRESETS[preset_name]["renderer"].get("bloom_passes", 2)
        config.config.renderer.bloom_downsample = _PRESETS[preset_name]["renderer"].get("bloom_downsample", 4)
        config.config.renderer.max_particles = _PRESETS[preset_name]["renderer"].get("max_particles", 900)

    # Setup directories
    preview_dir = Path("data/previews")
    preview_dir.mkdir(parents=True, exist_ok=True)

    # Core parameters
    width = config.config.camera.width
    height = config.config.camera.height
    dt = 1.0 / 30.0

    # Registry
    registry = PowerRegistry()
    # Discover powers, passing our configuration's exclude list
    discovered = registry.discover(exclude=config.config.powers.exclude)

    results: dict[str, dict[str, float]] = {}

    for name in config.config.powers.enabled:
        if power_names is not None and name not in power_names:
            continue
        if name not in discovered:
            print(f"Skipping {name} (not discovered)")
            continue

        power_class = discovered[name]
        power = power_class()

        # Preallocate systems for this run
        particle_system = ParticleSystem(max_particles=config.config.renderer.max_particles)
        effect_manager = EffectManager()
        audio_manager = MagicMock(spec=AudioManager)
        anim_controller = MagicMock()
        event_bus = EventBus()
        asset_loader = AssetLoader()
        post_fx = PostFxController()
        post_fx.preset = preset_name

        ctx = PowerContext(
            config=config,
            particles=particle_system,
            effects=effect_manager,
            animation=anim_controller,
            events=event_bus,
            frame_size=(width, height),
            assets=asset_loader,
            audio=audio_manager,
            post_fx=post_fx,
        )

        power.setup(ctx)

        # Build synthetic background frame (a grid pattern to see distortions clearly)
        bg_frame = np.zeros((height, width, 3), dtype=np.uint8)
        # Draw grid
        for y in range(0, height, 40):
            cv2.line(bg_frame, (0, y), (width, y), (40, 40, 40), 1)
        for x in range(0, width, 40):
            cv2.line(bg_frame, (x, 0), (x, height), (40, 40, 40), 1)

        # Instantiate effect engine for this run
        effect_engine = EffectEngine(
            (width, height),
            post_fx=post_fx,
            bloom_enabled=config.config.renderer.bloom_enabled,
            bloom_strength=config.config.renderer.bloom_strength,
            bloom_passes=config.config.renderer.bloom_passes,
            bloom_downsample=config.config.renderer.bloom_downsample,
        )

        # Metrics lists
        t_updates = []
        t_draws = []
        t_comps = []

        # Run enough frames to capture short-lived impacts and persistent powers.
        capture_frame = None
        best_visual_delta = -1.0
        for frame in range(36):
            # 1. Update phase
            t0 = time.perf_counter()
            particle_system.update(dt)
            effect_manager.update(dt)
            power.update([], None, dt)
            post_fx.update(dt)
            t_updates.append(time.perf_counter() - t0)

            # Trigger debug fire at frame 10
            if frame == 6:
                power.fire_debug((width // 2, height // 2), (300.0, -100.0))

            # 2. Draw phase
            t0 = time.perf_counter()
            effect_engine.clear_overlay()
            particle_system.draw(effect_engine.overlay_rgba)
            effect_manager.draw(effect_engine.overlay_rgba)
            power.draw(effect_engine.overlay_rgba)
            t_draws.append(time.perf_counter() - t0)

            # 3. Composition / Post-processing phase
            t0 = time.perf_counter()
            composited = effect_engine.compose(bg_frame, dt=dt)
            t_comps.append(time.perf_counter() - t0)

            alpha = effect_engine.overlay_rgba[:, :, 3]
            visual_score = float(np.count_nonzero(alpha)) + float(alpha.sum()) / 255.0
            if frame >= 6 and visual_score > best_visual_delta:
                best_visual_delta = visual_score
                capture_frame = composited.copy()

        # Teardown power
        power.teardown()

        # Default capture_frame if not captured
        if capture_frame is None:
            capture_frame = bg_frame.copy()

        # Calculate metrics (in milliseconds)
        avg_update = (sum(t_updates) / len(t_updates)) * 1000.0
        avg_draw = (sum(t_draws) / len(t_draws)) * 1000.0
        avg_comp = (sum(t_comps) / len(t_comps)) * 1000.0
        avg_total = avg_update + avg_draw + avg_comp
        fps = 1000.0 / avg_total if avg_total > 0 else 0.0

        results[name] = {
            "update": avg_update,
            "draw": avg_draw,
            "compose": avg_comp,
            "total": avg_total,
            "fps": fps,
        }

        print(f"Power '{name}':")
        print(f"  Update: {avg_update:6.2f} ms")
        print(f"  Draw:   {avg_draw:6.2f} ms")
        print(f"  Compose:{avg_comp:6.2f} ms")
        print(f"  Total:  {avg_total:6.2f} ms ({fps:5.1f} FPS)")

        # Create split-screen preview (Before | After)
        # We divide vertically in the center
        half_w = width // 2
        split_frame = np.zeros((height, width, 3), dtype=np.uint8)
        split_frame[:, :half_w] = cv2.resize(bg_frame, (half_w, height))
        split_frame[:, half_w:] = cv2.resize(capture_frame, (half_w, height))

        # Draw divider line
        cv2.line(split_frame, (half_w, 0), (half_w, height), (120, 120, 120), 2, cv2.LINE_AA)

        # Draw labels
        cv2.putText(
            split_frame, "BEFORE (INPUT)", (24, 40),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2, cv2.LINE_AA
        )
        cv2.putText(
            split_frame, f"AFTER ({power.display_name.upper()})", (half_w + 24, 40),
            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 255), 2, cv2.LINE_AA
        )

        # Save a preview at the configured runtime resolution.
        preview_path = preview_dir / f"{name}_preview.png"
        cv2.imwrite(str(preview_path), split_frame)

        # Save low-resolution preview (640x360)
        low_res = cv2.resize(split_frame, (640, 360), interpolation=cv2.INTER_AREA)
        preview_low_path = preview_dir / f"{name}_preview_low.png"
        cv2.imwrite(str(preview_low_path), low_res)

    return results


def main():
    presets = ["performance", "balanced", "cinematic"]
    all_results = {}
    for preset in presets:
        all_results[preset] = run_benchmark(preset)

    # Print final summary table
    print("\n" + "=" * 80)
    print("                      ANIMEVISION BENCHMARK SUMMARY TABLE")
    print("=" * 80)
    print(f"{'Power':<20} | {'Preset':<12} | {'Update (ms)':<11} | {'Draw (ms)':<10} | {'Compose (ms)':<12} | {'FPS':<6}")
    print("-" * 80)
    for power_name in all_results["balanced"].keys():
        for preset in presets:
            res = all_results[preset][power_name]
            print(f"{power_name:<20} | {preset:<12} | {res['update']:11.2f} | {res['draw']:10.2f} | {res['compose']:12.2f} | {res['fps']:5.1f}")
        print("-" * 80)
    print("=" * 80)


if __name__ == "__main__":
    main()
