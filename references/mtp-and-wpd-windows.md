# Windows MTP & WPD Engineering Reference

When USB Debugging (ADB) is unavailable on an Android device, Windows exposes the phone's internal storage and SD card over **MTP (Windows Portable Devices / WPD)**. Direct POSIX filesystem paths (`E:\`, `os.open`, `shutil.copy`) do not exist for MTP devices.

## 1. Reading Capacity, Free Space & Pushing Files (`Shell.Application`)

- Namespace `17` (`ssfDRIVES` / *This PC*) contains the connected phone item (`$_.Name -like "*<PhoneMatch>*"`).
- **Phantom SD Card Entry:** Some Android phones expose **two** items named `"SD card"`—one real volume with `System.Capacity > 0` and one placeholder with empty capacity. Always filter:
  ```powershell
  $_.Name -eq "SD card" -and $_.ExtendedProperty("System.Capacity") -gt 0
  ```
- **Stale Cached Free Space:** `Shell.Application` caches `ExtendedProperty("System.FreeSpace")` on an existing `$shell` COM object. Always instantiate a **fresh** `New-Object -ComObject Shell.Application` after `CopyHere` to read accurate post-transfer free bytes.
- **Hidden File Extensions in `$_.Name`:** When Windows Explorer hides known extensions, `$item.Name` returns `"Artist - Title"` instead of `"Artist - Title.mp3"`. Verify `CopyHere` completion by matching **either** `$_.Name -eq $filename` **or** `$_.Name -eq $stem`.
- **Silent Copy Flags:** Pass `0x0614` (`FOF_SILENT | FOF_NOCONFIRMATION | FOF_NOCONFIRMMKDIR | FOF_NOERRORUI`) to `$destFolder.CopyHere($src, 0x0614)`.

## 2. Preventing MTP Hangs & COM Exhaustion

Running `CopyHere` hundreds of times in a single persistent PowerShell runspace will eventually leak COM handles or stall indefinitely if the WPD driver pauses.

Mitigations built into `MTPStorage`:
1. **Persistent PowerShell Worker + Periodic Recycling:** Keep `powershell.exe` alive across calls to avoid ~0.8s CLR startup overhead per file, but **kill and respawn** it every **25 operations** (`_op_count >= 25`).
2. **Strict Execution Timeout:** Read stdout via a daemon thread + `Queue.get(timeout=45.0)`. If an operation exceeds 45s, kill the PowerShell process and retry up to 3 times under `mtp_lock`.
3. **Single-Threaded MTP Serialization:** Never run parallel `CopyHere` calls against WPD—serialize all MTP operations behind `mtp_lock` while downloading and FFmpeg-encoding run concurrently across worker threads.

## 3. Silent Deletion via WPD COM (`scripts/wpd_delete.ps1`)

`Shell.Application` `NameSpace(10).MoveHere($item, 0x0614)` (Recycle Bin) hangs on MTP devices, and `InvokeVerb("delete")` triggers blocking Windows confirmation popups.

Instead, `scripts/wpd_delete.ps1` uses `PortableDeviceApi.dll` (`PortableDeviceFTM`):
1. Extract the WPD device ID and Persistent Unique ID (PUID) from the Shell item's `Path`:
   `::{CLSID}\\?\usb#...#GUID\SID-...\...\<PUID>`
2. Open `IPortableDevice` with `PortableDeviceFTM`.
3. Call `IPortableDeviceContent.GetObjectIDsFromPersistentUniqueIDs()` to translate PUIDs (e.g. `{6B12F3ED-...}`) into volatile WPD Object IDs (e.g. `o3E`).
4. Call `IPortableDeviceContent.Delete(0, realIds, ref results)` for instant, silent deletion with zero UI prompts.

## 4. Authenticated `yt-dlp` Cookies Under Concurrency

- Never hardcode personal browser profiles or commit `cookies.txt`.
- When using Firefox cookies (`extract_cookies_from_browser`), extract **only** `.youtube.com` and `.google.com` cookies once at startup, strip any null bytes (`\x00`), and save to a local temporary `cookies.txt`.
- Give each worker thread its own copy (`cookies_<tid>.txt`) because `yt-dlp` updates/writes back to `cookiefile` on `YoutubeDL` exit, which causes Netscape format corruption if shared across parallel threads.
