import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { LANDING } from "@/constants/testIds";
import { DownloadButton } from "./DownloadButton";

export const QuickStart = ({ info }) => {
	const [copied, setCopied] = useState(false);
	const copy = () => {
		navigator.clipboard?.writeText(info.sha256).then(() => {
			setCopied(true);
			setTimeout(() => setCopied(false), 1800);
		}).catch(() => {});
	};
	return (
		<section className="mx-auto max-w-7xl px-6 py-24 lg:px-10">
			<div className="relative overflow-hidden rounded-[32px] border border-[#00F0FF]/20 bg-[#0D0F17] px-8 py-14 sm:px-14">
				<div className="absolute -bottom-24 left-1/3 h-64 w-96 rounded-full bg-[#00F0FF]/15 blur-3xl" aria-hidden="true" />
				<div className="relative flex flex-col items-start justify-between gap-8 lg:flex-row lg:items-center">
					<div>
						<h2 className="font-display text-3xl font-bold tracking-tight text-white sm:text-4xl">Give your desktop a robot.</h2>
						<p className="mt-3 text-sm text-slate-400">Press Ctrl+0, say what you want, and it's done.</p>
					</div>
					<DownloadButton info={info} testId={LANDING.finalDownload} />
				</div>
				{info?.available && (
					<div className="relative mt-10 flex flex-wrap items-center gap-3 border-t border-white/[0.06] pt-6 font-mono text-[11px] text-slate-500">
						<span>SHA-256</span>
						<code data-testid={LANDING.checksum} className="break-all text-slate-400">{info.sha256}</code>
						<button
							type="button"
							data-testid={LANDING.copyChecksum}
							onClick={copy}
							className="inline-flex items-center gap-1 rounded-full border border-white/10 px-2.5 py-1 text-slate-300 transition-[border-color] duration-200 hover:border-white/30"
						>
							{copied ? <Check size={12} /> : <Copy size={12} />} {copied ? "Copied" : "Copy"}
						</button>
					</div>
				)}
			</div>
		</section>
	);
};
