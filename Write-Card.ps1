# Writes an image to an SD card in a USB reader, only if the disk number and serial number both match. Then reads it back and compares.
# Run as administrator. Get-Disk shows both numbers. Everything on the card is erased.
param([Parameter(Mandatory)][int]$Number, [Parameter(Mandatory)][string]$Serial, [string]$Image = "$PSScriptRoot\build\steampie.img")
$ErrorActionPreference = 'Stop'; $here = $PSScriptRoot; $log = "$here\write.log"; $img = $Image
function Say($t) { "$(Get-Date -f HH:mm:ss) $t" | Add-Content $log }
Set-Content $log ''
try {
  $d = Get-Disk -Number $Number
  if ($d.SerialNumber.Trim() -ne $Serial -or $d.Size -gt 2TB -or $d.BusType -ne 'USB' -or $d.IsBoot -or $d.IsSystem) { throw "Disk $Number is not that card. Nothing written." }
  Add-Type -TypeDefinition @'
using System; using System.IO; using System.Runtime.InteropServices; using Microsoft.Win32.SafeHandles; using System.Security.Cryptography;
public static class Card {
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern SafeFileHandle CreateFileW(string n, uint a, uint s, IntPtr p, uint c, uint f, IntPtr t);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool DeviceIoControl(SafeFileHandle h, uint c, IntPtr i, int il, IntPtr o, int ol, out int r, IntPtr ov);
  static SafeFileHandle Open(string n, uint flags) { var h = CreateFileW(n, 0xC0000000, 3, IntPtr.Zero, 3, flags, IntPtr.Zero); if (h.IsInvalid) throw new IOException(n + " error " + Marshal.GetLastWin32Error()); return h; }
  static void Ctl(SafeFileHandle h, uint c, string what) { int r; if (!DeviceIoControl(h, c, IntPtr.Zero, 0, IntPtr.Zero, 0, out r, IntPtr.Zero)) throw new IOException(what + " error " + Marshal.GetLastWin32Error()); }
  public static SafeFileHandle LockVolume(string v) { var h = Open(v, 0); Ctl(h, 0x90018, "lock"); Ctl(h, 0x90020, "dismount"); return h; }
  static int Fill(Stream s, byte[] b) { int n = 0, k; while (n < b.Length && (k = s.Read(b, n, b.Length - n)) > 0) n += k; return n; }
  public static void Write(string img, string disk) {
    var b = new byte[4 << 20];
    using (var i = File.OpenRead(img)) using (var h = Open(disk, 0x80000000)) using (var o = new FileStream(h, FileAccess.ReadWrite, 1)) {
      var first = new byte[4 << 20]; int fn = Fill(i, first), n;  // partition table goes last, so a broken write never looks finished
      o.Seek(fn, SeekOrigin.Begin);
      while ((n = Fill(i, b)) > 0) o.Write(b, 0, n);
      o.Seek(0, SeekOrigin.Begin); o.Write(first, 0, fn); o.Flush(true);
    } }
  public static string Hash(string path, long len, bool raw) {
    var b = new byte[4 << 20]; using (var sha = SHA256.Create())
    using (var s = raw ? new FileStream(Open(path, 0), FileAccess.Read, 1) : File.OpenRead(path)) {
      while (len > 0) { int want = (int)Math.Min(b.Length, len), n = 0, k; while (n < want && (k = s.Read(b, n, want - n)) > 0) n += k; if (n == 0) break; sha.TransformBlock(b, 0, n, null, 0); len -= n; }
      sha.TransformFinalBlock(b, 0, 0); return BitConverter.ToString(sha.Hash).Replace("-", ""); } }
}
'@
  $len = (Get-Item $img).Length; if ($len % 512) { throw 'image size' }
  $locks = @(Get-Partition -DiskNumber $Number | Where-Object DriveLetter | ForEach-Object { [Card]::LockVolume("\\.\$($_.DriveLetter):") })
  Say "writing $len bytes"
  [Card]::Write($img, "\\.\PhysicalDrive$Number"); Say 'written, reading back'
  $a = [Card]::Hash($img, $len, $false); $b = [Card]::Hash("\\.\PhysicalDrive$Number", $len, $true)
  Say "image $a"; Say "card  $b"; $locks | ForEach-Object { $_.Dispose() }
  if ($a -eq $b) { Say 'RESULT identical' } else { Say 'RESULT DIFFERENT' }
} catch { Say "RESULT failed: $_" }
