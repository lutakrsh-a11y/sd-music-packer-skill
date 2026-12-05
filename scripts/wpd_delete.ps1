param(
    [Parameter(Mandatory=$true)]
    [string]$DeviceId,
    [Parameter(Mandatory=$true)]
    [string[]]$PersistentIds
)

$csharp = @"
using System;
using System.Runtime.InteropServices;

public static class WpdDeleter {
    [StructLayout(LayoutKind.Sequential)]
    public struct PROPVARIANT {
        public ushort vt;
        public ushort wReserved1;
        public ushort wReserved2;
        public ushort wReserved3;
        public IntPtr val;
        public IntPtr extra;
    }

    [ComImport, Guid("625e2df8-6392-4cf0-9ad1-3cfa5f17775c"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPortableDevice {
        void Open([MarshalAs(UnmanagedType.LPWStr)] string pszPnPDeviceID, [MarshalAs(UnmanagedType.Interface)] IPortableDeviceValues pClientInfo);
        void SendCommand(uint dwFlags, [MarshalAs(UnmanagedType.Interface)] IPortableDeviceValues pParameters, [MarshalAs(UnmanagedType.Interface)] out IPortableDeviceValues ppResults);
        void Content([MarshalAs(UnmanagedType.Interface)] out IPortableDeviceContent ppContent);
        void Capabilities(out IntPtr ppCapabilities);
        void Cancel();
        void Close();
        void Advise(uint dwFlags, IntPtr pCallback, [MarshalAs(UnmanagedType.Interface)] IPortableDeviceValues pParameters, [MarshalAs(UnmanagedType.LPWStr)] out string ppszCookie);
        void Unadvise([MarshalAs(UnmanagedType.LPWStr)] string pszCookie);
        void GetPnPDeviceID([MarshalAs(UnmanagedType.LPWStr)] out string ppszPnPDeviceID);
    }

    [ComImport, Guid("6a96ed84-7c73-4480-9938-bf5af477d426"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPortableDeviceContent {
        void EnumObjects(uint dwFlags, [MarshalAs(UnmanagedType.LPWStr)] string pszParentObjectID, [MarshalAs(UnmanagedType.Interface)] IPortableDeviceValues pFilter, out IntPtr ppenum);
        void Properties(out IntPtr ppProperties);
        void Transfer(out IntPtr ppResources);
        void CreateObjectWithPropertiesOnly([MarshalAs(UnmanagedType.Interface)] IPortableDeviceValues pValues, [MarshalAs(UnmanagedType.LPWStr)] ref string ppszObjectID);
        void CreateObjectWithPropertiesAndData([MarshalAs(UnmanagedType.Interface)] IPortableDeviceValues pValues, out IntPtr ppData, ref uint pdwOptimalWriteBufferSize, [MarshalAs(UnmanagedType.LPWStr)] ref string ppszCookie);
        [PreserveSig]
        int Delete(uint dwOptions, [MarshalAs(UnmanagedType.Interface)] IPortableDevicePropVariantCollection pObjectIDs, [In, Out, MarshalAs(UnmanagedType.Interface)] ref IPortableDevicePropVariantCollection ppResults);
        [PreserveSig]
        int GetObjectIDsFromPersistentUniqueIDs([MarshalAs(UnmanagedType.Interface)] IPortableDevicePropVariantCollection pPersistentUniqueIDs, [MarshalAs(UnmanagedType.Interface)] out IPortableDevicePropVariantCollection ppObjectIDs);
    }

    [ComImport, Guid("6848f6f2-3155-4f86-b6f5-263eeeab3143"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPortableDeviceValues {}

    [ComImport, Guid("89b2e422-4f1b-4316-bcef-a44afea83eb3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPortableDevicePropVariantCollection {
        void GetCount(out uint pcElems);
        void GetAt(uint dwIndex, out PROPVARIANT pValue);
        void Add(ref PROPVARIANT pValue);
        void GetType(out ushort pvt);
        void ChangeType(ushort vt);
        void Clear();
        void RemoveAt(uint dwIndex);
    }

    [ComImport, Guid("f7c0039a-4762-488a-b4b3-760ef9a1ba9b")]
    public class PortableDeviceFTM {}

    [ComImport, Guid("0c15d503-d017-47ce-9016-7b3f978721cc")]
    public class PortableDeviceValues {}

    [ComImport, Guid("08a99e2f-6d6d-4b80-af5a-baf2bcbe4cb9")]
    public class PortableDevicePropVariantCollection {}

    public static string DeleteByPuids(string deviceId, string[] puids) {
        var device = (IPortableDevice)new PortableDeviceFTM();
        device.Open(deviceId, (IPortableDeviceValues)new PortableDeviceValues());
        try {
            IPortableDeviceContent content;
            device.Content(out content);
            var puidCol = (IPortableDevicePropVariantCollection)new PortableDevicePropVariantCollection();
            foreach (var puid in puids) {
                var pv = new PROPVARIANT { vt = 31, val = Marshal.StringToCoTaskMemUni(puid) };
                puidCol.Add(ref pv);
                Marshal.FreeCoTaskMem(pv.val);
            }
            IPortableDevicePropVariantCollection realIds = null;
            int hrMap = content.GetObjectIDsFromPersistentUniqueIDs(puidCol, out realIds);
            if (hrMap != 0 || realIds == null) {
                return string.Format("MAP_FAILED hr=0x{0:X8}", hrMap);
            }
            uint mappedCount = 0;
            realIds.GetCount(out mappedCount);
            IPortableDevicePropVariantCollection results = null;
            int hrDel = content.Delete(0, realIds, ref results);
            return string.Format("MAPPED={0} DELETE_HR=0x{1:X8}", mappedCount, hrDel);
        } finally {
            device.Close();
        }
    }
}
"@

Add-Type -TypeDefinition $csharp -Language CSharp
[WpdDeleter]::DeleteByPuids($DeviceId, $PersistentIds)
