import cv2
import numpy as np


def detect_flow_axis(image_path: str, output_path: str = "flow_overlay.png", grid_step: int = 100):
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Could not read {image_path}")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)

    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=5)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=5)

    Jxx = np.mean(gx * gx)
    Jyy = np.mean(gy * gy)
    Jxy = np.mean(gx * gy)

    grad_angle = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy)

    flow_angle = grad_angle + np.pi / 2.0
    flow_deg = (np.degrees(flow_angle)) % 180.0

    dx = np.cos(flow_angle)
    dy = np.sin(flow_angle)

    overlay = img.copy()
    h, w = img.shape[:2]
    arrow_len = int(grid_step * 0.45)

    for y in range(grid_step // 2, h, grid_step):
        for x in range(grid_step // 2, w, grid_step):
            x2 = int(x + dx * arrow_len)
            y2 = int(y + dy * arrow_len)
            cv2.arrowedLine(
                overlay,
                (x, y),
                (x2, y2),
                (0, 220, 255),
                2,
                tipLength=0.3,
            )

    label = f"Flow Axis: {flow_deg:.1f} deg"
    cv2.rectangle(overlay, (10, 10), (310, 50), (0, 0, 0), -1)
    cv2.putText(overlay, label, (20, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 255), 2)

    cv2.imwrite(output_path, overlay)
    print(f"Detected dominant flow axis: {flow_deg:.1f} degrees")
    print(f"Saved annotated image to {output_path}")


if __name__ == "__main__":
    detect_flow_axis("test_flow.png")