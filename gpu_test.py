
import torch

print("PyTorch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())

if torch.cuda.is_available():
    device = torch.device("cuda")
    print("GPU:", torch.cuda.get_device_name(0))

    x = torch.randn(5000, 5000, device=device)
    y = x @ x
    torch.cuda.synchronize()

    print("GPU computation successful!")
    print("Result:", y.shape)
