import { LANDING } from "@/constants/testIds";
import { useDownloadInfo } from "@/hooks/useDownloadInfo";
import { Commands } from "@/components/landing/Commands";
import { DownloadButton } from "@/components/landing/DownloadButton";
import { Features } from "@/components/landing/Features";
import { Hero } from "@/components/landing/Hero";
import { QuickStart } from "@/components/landing/QuickStart";

export default function Landing() {
	const info = useDownloadInfo();
	return (
		<div className="landing min-h-screen bg-[#08090E] text-slate-200">
			<div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_70%_-10%,rgba(0,240,255,0.10),transparent_55%)]" aria-hidden="true" />
			<header className="relative mx-auto flex max-w-7xl items-center justify-between px-6 py-6 lg:px-10">
				<a href="/" className="flex items-center gap-3">
					<img src="/ada.png" alt="ADA" className="h-9 w-9" />
					<span className="font-display text-lg font-bold tracking-tight text-white">
						ADA <span className="hidden font-normal text-slate-500 sm:inline">Desktop Agent</span>
					</span>
				</a>
				<DownloadButton info={info} testId={LANDING.navDownload} size="sm" />
			</header>
			<main className="relative">
				<Hero info={info} />
				<Commands />
				<Features />
				<QuickStart info={info} />
			</main>
			<footer className="relative mx-auto max-w-7xl px-6 pb-12 font-mono text-[11px] text-slate-600 lg:px-10">
				ADA Desktop Agent · offline Kokoro voice (Apache-2.0) · Three.js · Qt for Python
			</footer>
		</div>
	);
}
