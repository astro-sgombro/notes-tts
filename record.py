import sounddevice as sd
import soundfile as sf
import numpy as np
import sys
import queue

def list_devices():
    print("\n--- Audio Devices ---")
    devices = sd.query_devices()
    hostapis = sd.query_hostapis()
    
    for i, dev in enumerate(devices):
        api_name = hostapis[dev['hostapi']]['name']
        print(f"{i}: {dev['name']} (In: {dev['max_input_channels']}, Out: {dev['max_output_channels']}, API: {api_name})")
    
    return devices

def find_loopback_candidates(devices):
    """
    Returns a lists of (index, priority_score, name) tuples.
    Priority:
    3: WASAPI Speakers (Software loopback) - Best quality usually
    2: "Stereo Mix" / "Missaggio stereo" (Hardware loopback)
    1: Others
    """
    candidates = []
    hostapis = sd.query_hostapis()
    
    for i, dev in enumerate(devices):
        name = dev['name'].lower()
        api_name = hostapis[dev['hostapi']]['name']
        
        # Priority 2: Hardware Stereo Mix (Fallback)
        if "stereo" in name and ("mix" in name or "missaggio" in name):
            candidates.append((i, 2, dev['name'], api_name))
            continue
            
        # Priority 3: WASAPI Output (Speakers/Headphones) - Primary
        # We look for output channels because we will loopback them
        if api_name == "Windows WASAPI" and dev['max_output_channels'] > 0:
            candidates.append((i, 3, dev['name'], api_name))
            continue
            
    # Sort by priority desc
    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates

def create_stream_robust(device_id, is_loopback=False, samplerate=48000, block_size=4096, callback=None):
    # Configurations to try: (channels, rate)
    rates_to_try = []
    if samplerate not in [48000, 44100, 16000]:
        rates_to_try.append(samplerate)
    rates_to_try.extend([48000, 44100, 16000, 8000])
    
    unique_rates = []
    for r in rates_to_try:
        if r not in unique_rates:
            unique_rates.append(r)
            
    configs = []
    for r in unique_rates:
        configs.append((2, r))
        configs.append((1, r))

    # WASAPI specific handling
    extra_settings = None
    try:
        dev_info = sd.query_devices(device_id)
        hostapis = sd.query_hostapis()
        api_name = hostapis[dev_info['hostapi']]['name']
        
        if is_loopback and api_name == 'Windows WASAPI':
            # Try to enable loopback
            from sounddevice import WasapiSettings
            try:
                extra_settings = WasapiSettings(loopback=True)
            except TypeError:
                try:
                    extra_settings = WasapiSettings(exclusive=False)
                    extra_settings.loopback = True
                except:
                    pass
    except:
        pass

    last_error = None
    
    for channels, rate in configs:
        try:
            # print(f"    Trying {rate}Hz {channels}ch ... ", end="")
            stream = sd.InputStream(
                device=device_id,
                channels=channels,
                samplerate=rate,
                blocksize=block_size,
                dtype='float32',
                callback=callback,
                extra_settings=extra_settings
            )
            # print("OK")
            return stream, channels, rate
        except Exception as e:
            # print(f"Fail: {e}")
            last_error = e
            
    raise last_error

def record_audio(mic_id, filename="recording.wav", requested_samplerate=48000):
    block_size = 4096 
    q_mic = queue.Queue()
    q_loop = queue.Queue()
    
    def mic_callback(indata, frames, time, status):
        q_mic.put(indata.copy())

    def loop_callback(indata, frames, time, status):
        q_loop.put(indata.copy())

    # 1. Init Mic (User selected)
    print(f"\n🎤 Initializing Microphone (ID {mic_id})...")
    try:
        mic_stream, mic_ch, mic_rate = create_stream_robust(mic_id, is_loopback=False, samplerate=requested_samplerate, callback=mic_callback)
        print(f"   ✅ Mic OK: {mic_rate}Hz, {mic_ch}ch")
    except Exception as e:
        print(f"❌ Failed to initialize Microphone: {e}")
        return

    # 2. Init Loopback (Auto-search with Signal Detection)
    print(f"\n💻 Auto-detecting active System Audio...")
    devices = sd.query_devices()
    candidates = find_loopback_candidates(devices)
    
    selected_stream = None
    selected_ch = 0
    selected_rate = 0
    selected_id = -1
    
    # First pass: Look for device with ACTUAL AUDIO SIGNAL
    for idx, priority, name, api in candidates:
        try:
            # Init temp stream
            temp_q = queue.Queue()
            def temp_cb(indata, f, t, s): temp_q.put(indata.copy())
            
            s, ch, r = create_stream_robust(idx, is_loopback=True, samplerate=mic_rate, callback=temp_cb)
            
            # Listen briefly (200ms) to check for signal
            is_active = False
            with s:
                for _ in range(5):
                    try:
                        d = temp_q.get(timeout=0.1)
                        if np.sqrt(np.mean(d**2)) > 0.001: # Threshold
                            is_active = True
                            break
                    except:
                        pass
            
            if is_active:
                print(f"   ✅ Found ACTIVE signal on [{idx}] {name}")
                # Re-create persistent stream
                loop_stream, loop_ch, loop_rate = create_stream_robust(idx, is_loopback=True, samplerate=mic_rate, callback=loop_callback)
                selected_stream = loop_stream
                selected_ch = loop_ch
                selected_rate = loop_rate
                selected_id = idx
                break
            else:
                # Keep as backup if compatible
                if selected_stream is None:
                     # Store first compatible device even if silent
                     print(f"   (Compatible but silent: [{idx}] {name})")
                     selected_stream, selected_ch, selected_rate = create_stream_robust(idx, is_loopback=True, samplerate=mic_rate, callback=loop_callback)
                     selected_id = idx
                     selected_ch = ch
                     selected_rate = r
                else:
                    pass # Already have a backup
                    
        except:
            continue
            
    if selected_stream is None:
        print("\n❌ Could not find ANY working loopback device.")
        return
        
    loop_stream = selected_stream
    loop_rate = selected_rate
    
    # Start Recording
    final_rate = mic_rate 
    print(f"\n✅ RECORDING STARTED on Device {selected_id}")
    print(f"   Mic: {mic_rate}Hz | Loop: {loop_rate}Hz")
    print("🔴 Press Ctrl+C to stop.")

    try:
        with mic_stream, loop_stream:
            with sf.SoundFile(filename, mode='w', samplerate=final_rate, channels=1) as file:
                print("   (Data checks: Mic Queue size={}, Loop Queue size={})".format(q_mic.qsize(), q_loop.qsize()))
                
                while True:
                    # Get Mic Data (Non-blocking fallback)
                    try:
                        mic_data = q_mic.get(timeout=1)
                    except queue.Empty:
                        print(" [Mic Stall] ", end="", flush=True)
                        # Generate silence compatible with last known mic block
                        mic_data = np.zeros((block_size, mic_ch), dtype='float32')

                    # Get Loop Data (Non-blocking fallback)
                    try:
                        loop_data = q_loop.get(timeout=1)
                    except queue.Empty:
                        print(" [Loop Stall] ", end="", flush=True)
                         # Generate silence compatible with last known loop block
                        loop_data = np.zeros((block_size, loop_ch), dtype='float32')

                    # Convert Mic to Mono
                    if mic_data.ndim > 1:
                        mic_mono = np.mean(mic_data, axis=1, keepdims=True)
                    else:
                        mic_mono = mic_data.reshape(-1, 1)

                    # Handle Loop Data (Drain extra if loop is faster)
                    loop_packets = [loop_data]
                    while not q_loop.empty():
                        try:
                            # Drain up to 5 extra packets to avoid drift, but don't drain all if too fast
                            if len(loop_packets) > 5: break
                            loop_packets.append(q_loop.get_nowait())
                        except queue.Empty:
                            break
                    
                    if loop_packets:
                        loop_full = np.concatenate(loop_packets, axis=0)
                    else:
                        loop_full = np.zeros_like(mic_mono)
                    
                    # Convert Loop to Mono
                    if loop_full.ndim > 1:
                        loop_mono = np.mean(loop_full, axis=1, keepdims=True)
                    else:
                        loop_mono = loop_full.reshape(-1, 1)
                        
                    # Resample Loop
                    target_len = len(mic_mono)
                    current_len = len(loop_mono)
                    
                    if current_len != target_len:
                        indices = np.linspace(0, current_len - 1, target_len)
                        indices = np.round(indices).astype(int)
                        indices = np.clip(indices, 0, current_len - 1)
                        loop_resampled = loop_mono[indices]
                    else:
                        loop_resampled = loop_mono
                        
                    # Mix
                    mixed = mic_mono + loop_resampled
                    mixed = np.clip(mixed, -1.0, 1.0)
                    
                    # Debug RMS (Visual Feedback)
                    mic_rms = np.sqrt(np.mean(mic_mono**2))
                    loop_rms = np.sqrt(np.mean(loop_resampled**2))
                    # ALWAYS print to see what's happening
                    print(f"\r🎤 {mic_rms:.4f} | 💻 {loop_rms:.4f}   ", end="", flush=True)

                    file.write(mixed)

    except KeyboardInterrupt:
        print("\n⏹️ Recording stopped.")
    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    devices = list_devices()
    
    print("\nSelect INPUT device for MICROPHONE:")
    try:
        mic_idx = int(input("Device ID: "))
    except ValueError:
        print("Invalid input.")
        sys.exit(1)
        
    # Auto-Loopback logic is inside record_audio now
    record_audio(mic_idx)
