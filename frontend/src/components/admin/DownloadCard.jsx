import { adminApi } from "../../api/adminApi";
import { Btn, useAdmin } from "./ui";

export default function DownloadCard({ files }) {
  const { say } = useAdmin();
  const save = async ({ dataset, format }) => {
    try {
      const url = URL.createObjectURL(await adminApi.download(dataset, format));
      const a = Object.assign(document.createElement("a"), { href: url, download: `hs-${dataset}.${format}` });
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch { say("Download failed. Please try again.", "error"); }
  };
  return (
    <div className="flex flex-col gap-2 items-start">
      {files.map((f) => <Btn key={f.label} onClick={() => save(f)}><span className="material-symbols-outlined text-[18px]" aria-hidden="true">download</span>{f.label}</Btn>)}
    </div>
  );
}
