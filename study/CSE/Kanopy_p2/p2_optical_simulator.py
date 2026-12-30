import argparse
import csv
import json
import numpy as np
import cv2


def fresnel_bubble_patch(radius_px: int, n_fluid: float = 1.47, n_air: float = 1.0, bg_val: float = 210.0) -> np.ndarray:
    """
    Renders a spherical air bubble using Snell's Law & Fresnel reflection equations.
    Produces natural bright Fresnel edge glow caused by refractive index mismatch.
    """
    pad = 2
    size = 2 * (radius_px + pad) + 1
    yy, xx = np.mgrid[-radius_px - pad : radius_px + pad + 1, -radius_px - pad : radius_px + pad + 1]
    r_norm = np.sqrt(xx**2 + yy**2) / float(radius_px)

    patch = np.full((size, size), bg_val, dtype=np.float32)
    alpha = np.zeros((size, size), dtype=np.float32)

    inside = r_norm <= 1.0
    r_in = np.clip(r_norm[inside], 0.0, 0.9999)

    sin_theta_i = r_in
    cos_theta_i = np.sqrt(1.0 - sin_theta_i**2)

    sin_theta_t = (n_fluid / n_air) * sin_theta_i

    tir = sin_theta_t >= 1.0
    reflectance = np.ones_like(sin_theta_i)

    non_tir = ~tir
    if np.any(non_tir):
        ci = cos_theta_i[non_tir]
        st = sin_theta_t[non_tir]
        ct = np.sqrt(np.clip(1.0 - st**2, 0.0, 1.0))

        rs = ((n_fluid * ci - n_air * ct) / (n_fluid * ci + n_air * ct + 1e-8)) ** 2
        rp = ((n_fluid * ct - n_air * ci) / (n_fluid * ct + n_air * ci + 1e-8)) ** 2
        reflectance[non_tir] = 0.5 * (rs + rp)

    rim_shadow = np.exp(-((r_in - 0.97) ** 2) / (2 * 0.03**2)) * 55.0
    intensity = bg_val * (1.0 + 0.08 * cos_theta_i) + (255.0 - bg_val) * np.clip(reflectance * 1.15, 0.0, 1.0) - rim_shadow

    patch[inside] = np.clip(intensity, 0, 255)
    alpha[inside] = 1.0

    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.6)
    return patch, alpha


def simulate_fluid_image(
    out_img: str = "sim_fluid.png",
    out_json: str = "sim_ground_truth.json",
    out_csv: str = "sim_ground_truth.csv",
    n_particles: int = 35,
    n_bubbles: int = 25,
    n_fluid: float = 1.47,
    seed: int = 42,
):
    np.random.seed(seed)
    H, W = 1000, 1000
    bg_val = 210.0

    img = np.full((H, W), bg_val, dtype=np.float32)

    box_x1, box_y1, box_x2, box_y2 = 250, 250, 750, 750
    um_per_px = 10000.0 / (box_x2 - box_x1)
    cv2.rectangle(img, (box_x1, box_y1), (box_x2, box_y2), 30.0, 4)

    ground_truth = []

    for i in range(n_particles):
        r_px = int(np.random.choice([3, 4, 5, 7, 9, 11]))
        cx = int(np.random.randint(box_x1 + 25, box_x2 - 25))
        cy = int(np.random.randint(box_y1 + 25, box_y2 - 25))
        shade = float(np.random.randint(15, 50))
        cv2.circle(img, (cx, cy), r_px, shade, -1, lineType=cv2.LINE_AA)

        ground_truth.append({
            "id": f"p_{i}",
            "class": "particle",
            "x_px": cx,
            "y_px": cy,
            "radius_px": r_px,
            "diameter_um": round(2 * r_px * um_per_px, 2),
        })

    for i in range(n_bubbles):
        r_px = int(np.random.randint(7, 16))
        cx = int(np.random.randint(box_x1 + 25, box_x2 - 25))
        cy = int(np.random.randint(box_y1 + 25, box_y2 - 25))

        patch, alpha = fresnel_bubble_patch(r_px, n_fluid=n_fluid, n_air=1.0, bg_val=bg_val)
        half = patch.shape[0] // 2
        y1, y2 = cy - half, cy + half + 1
        x1, x2 = cx - half, cx + half + 1

        if y1 >= 0 and y2 <= H and x1 >= 0 and x2 <= W:
            img[y1:y2, x1:x2] = patch * alpha + img[y1:y2, x1:x2] * (1.0 - alpha)

        ground_truth.append({
            "id": f"b_{i}",
            "class": "bubble",
            "x_px": cx,
            "y_px": cy,
            "radius_px": r_px,
            "diameter_um": round(2 * r_px * um_per_px, 2),
        })

    noise = np.random.normal(0, 2.5, img.shape)
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    img_bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    cv2.imwrite(out_img, img_bgr)

    meta = {
        "image": out_img,
        "resolution_px": [W, H],
        "reference_square_px": [box_x1, box_y1, box_x2, box_y2],
        "um_per_px": um_per_px,
        "refractive_index_fluid": n_fluid,
        "refractive_index_air": 1.0,
        "objects": ground_truth,
    }
    with open(out_json, "w") as f:
        json.dump(meta, f, indent=2)

    with open(out_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "class", "x_px", "y_px", "radius_px", "diameter_um"])
        writer.writeheader()
        writer.writerows(ground_truth)

    print(f"Generated {out_img} | {n_particles} particles, {n_bubbles} Fresnel bubbles (n={n_fluid})")
    print(f"Saved ground truth to {out_json} and {out_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Optical Physics Fluid Particle & Fresnel Bubble Simulator")
    parser.add_argument("--out", default="sim_fluid.png", help="Output image path")
    parser.add_argument("--particles", type=int, default=35, help="Number of solid particles")
    parser.add_argument("--bubbles", type=int, default=25, help="Number of air bubbles")
    parser.add_argument("--n-fluid", type=float, default=1.47, help="Refractive index of fluid")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    simulate_fluid_image(
        out_img=args.out,
        n_particles=args.particles,
        n_bubbles=args.bubbles,
        n_fluid=args.n_fluid,
        seed=args.seed,
    )