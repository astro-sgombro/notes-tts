import sounddevice as sd

print(f"SD Version: {sd.__version__}")
try:
    s = sd.WasapiSettings(exclusive=True)
    print("Init(exclusive=True) works")
    if hasattr(s, 'loopback'):
        print("Has loopback attribute")
    else:
        print("No loopback attribute")
        print(f"Dir: {dir(s)}")
except Exception as e:
    print(f"Init(exclusive) failed: {e}")

try:
    s = sd.WasapiSettings()
    s.loopback = True
    print("Set loopback attribute success")
except Exception as e:
    print(f"Set loopback attribute failed: {e}")
