import { Download } from "lucide-react";
import { DOWNLOAD_URL } from "@/hooks/useDownloadInfo";

export const DownloadButton = ({ info, testId, size = "lg" }) => {
	const available = info?.available;
	const pad = size === "lg" ? "px-7 py-4 text-base" : "px-4 py-2 text-sm";
	if (info && !available) {
		return (
			<span
				data-testid={testId}
				aria-disabled="true"
				className={`inline-flex items-center gap-2 rounded-full border border-white/10 text-slate-400 ${pad} font-semibold cursor-not-allowed`}
			>
				<Download size={18} /> Installer is being built
			</span>
		);
	}
	return (
		<a
			data-testid={testId}
			href={DOWNLOAD_URL}
			download
			className={`group inline-flex items-center gap-2 whitespace-nowrap rounded-full bg-[#00F0FF] text-[#08090E] ${pad} font-bold shadow-[0_0_30px_rgba(0,240,255,0.35)] transition-[transform,box-shadow,background-color] duration-200 hover:-translate-y-0.5 hover:bg-white hover:shadow-[0_0_45px_rgba(0,240,255,0.55)]`}
		>
			<Download size={18} className="transition-transform duration-200 group-hover:translate-y-0.5" />
			{size === "sm" ? (
				<>
					<span className="sm:hidden">Download</span>
					<span className="hidden sm:inline">Download for Windows</span>
				</>
			) : (
				"Download for Windows"
			)}
		</a>
	);
};
