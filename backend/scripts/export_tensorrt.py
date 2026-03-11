import os
from ultralytics import YOLO

def export_to_tensorrt(model_path="yolov8n.pt", img_size=640, half=True):
    """
    Exports a YOLO PyTorch model to a TensorRT engine file for optimized NVIDIA GPU inference.
    Requires tensorrt to be installed and an NVIDIA GPU.
    """
    print(f"Loading YOLO model from {model_path}...")
    try:
        model = YOLO(model_path)
    except Exception as e:
        print(f"Failed to load model: {e}")
        return False
        
    print(f"Starting TensorRT export for {model_path}...")
    print(f"Settings: imgsz={img_size}, half_precision={half}")
    
    try:
        # Export to ONNX first, then to TensorRT engine
        export_path = model.export(
            format="engine",
            imgsz=img_size,
            half=half, # FP16 quantization for speed
            device="0", # Assume GPU 0
            workspace=4, # 4GB workspace for TensorRT builder
        )
        print(f"Successfully exported to: {export_path}")
        return True
    except Exception as e:
        print(f"Export failed: {e}")
        print("\nNote: TensorRT export requires an NVIDIA GPU and 'tensorrt' pip package.")
        print("Usually this is run inside the production container or on the target hardware.")
        return False

if __name__ == "__main__":
    import sys
    
    # Allow passing custom model name, defaults to yolov8n.pt (Nano)
    target_model = sys.argv[1] if len(sys.argv) > 1 else "yolov8n.pt"
    
    success = export_to_tensorrt(model_path=target_model)
    if not success:
        sys.exit(1)
