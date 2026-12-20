async function showRelease() {
  const response = await fetch("/release.json", { cache: "no-store" });
  if (!response.ok) return;
  const r = await response.json();
  if (
    r.package !== "com.cityguide.app" ||
    !/^[a-f0-9]{64}$/.test(r.sha256) ||
    !Number.isSafeInteger(r.bytes) ||
    r.bytes <= 0 ||
    !r.version ||
    !r.minSdk ||
    !r.date ||
    !r.notes ||
    !(r.url === "/CityGuide-" + r.version + ".apk" || /^https:\/\//.test(r.url))
  )
    return;
  const head = await fetch(r.url, { method: "HEAD", cache: "no-store" });
  if (!head.ok || Number(head.headers.get("content-length")) !== r.bytes)
    return;
  const info = document.createElement("p");
  info.textContent =
    "v" +
    r.version +
    " · " +
    r.date +
    " · " +
    (r.bytes / 1000000).toFixed(1) +
    " MB · Android API " +
    r.minSdk +
    " and newer. " +
    r.notes;
  const checksum = document.createElement("code");
  checksum.textContent = "SHA-256 " + r.sha256;
  const button = document.createElement("button");
  button.textContent = "Verify and download APK";
  button.onclick = async () => {
    if (!window.crypto?.subtle) {
      button.replaceWith(
        "Open this page over HTTPS or localhost to verify your download.",
      );
      return;
    }
    button.disabled = true;
    button.textContent = "Verifying APK…";
    try {
      const file = await fetch(r.url, { cache: "no-store" });
      if (!file.ok) throw Error();
      const data = await file.arrayBuffer();
      const digest = await crypto.subtle.digest("SHA-256", data);
      const hash = Array.from(new Uint8Array(digest), (n) =>
        n.toString(16).padStart(2, "0"),
      ).join("");
      if (data.byteLength !== r.bytes || hash !== r.sha256) throw Error();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([data], { type: "application/vnd.android.package-archive" }),
      );
      a.download = "CityGuide-" + r.version + ".apk";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 60000);
      button.disabled = false;
      button.textContent = "Download again";
    } catch {
      button.replaceWith("Download failed verification. Please retry later.");
    }
  };
  document
    .querySelector("#release")
    .replaceChildren(info, checksum, document.createElement("p"), button);
}
showRelease().catch(() => {});
