import { motion } from "framer-motion";
import { Keyboard, ShieldCheck } from "lucide-react";
import { LANDING } from "@/constants/testIds";
import { DownloadButton } from "./DownloadButton";
import { RobotStage } from "./RobotStage";

const fade = (d) => ({ initial: { opacity: 0, y: 18 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.6, delay: d } });

export const Hero = ({ info }) => (
	<section className="relative mx-auto grid max-w-7xl items-center gap-16 px-6 pb-24 pt-14 lg:grid-cols-[1.15fr_1fr] lg:px-10 lg:pt-20">
		<div>
			<motion.p {...fade(0)} className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#00F0FF]/30 bg-[#00F0FF]/5 px-3 py-1 font-mono text-[11px] uppercase tracking-[0.2em] text-[#7DF9FF]">
				<Keyboard size={13} /> Windows 10 / 11 · Press Ctrl+0
			</motion.p>
			<motion.h1 {...fade(0.08)} className="font-display text-4xl font-extrabold leading-[1.02] tracking-tight text-white sm:text-5xl lg:text-6xl">
				A little anime robot
				<br />
				that <span className="text-[#00F0FF]">runs your PC</span> for you.
			</motion.h1>
			<motion.p {...fade(0.16)} className="mt-7 max-w-xl text-base leading-relaxed text-slate-400 md:text-lg">
				Press Ctrl+0 and say <span className="text-slate-200">“Open WhatsApp, find Ghar and send Hello.”</span> ADA hears you, does it
				on its own — no clicks, no permission pop-ups — and tells you when it's done in a natural voice.
			</motion.p>
			<motion.div {...fade(0.24)} className="mt-10 flex flex-wrap items-center gap-4">
				<DownloadButton info={info} testId={LANDING.heroDownload} />
				<a
					href="#demo"
					data-testid={LANDING.heroSeeDemo}
					className="rounded-full border border-white/15 px-6 py-4 text-sm font-semibold text-slate-200 transition-[border-color,background-color] duration-200 hover:border-white/40 hover:bg-white/5"
				>
					See what it can do
				</a>
			</motion.div>
			<motion.p {...fade(0.3)} data-testid={LANDING.downloadMeta} className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-xs text-slate-500">
				<span className="inline-flex items-center gap-1.5">
					<ShieldCheck size={13} className="text-[#34C759]" /> Installs for your account only · no admin
				</span>
				<span>v{info?.version || "2.1.0"}</span>
				{info?.available && <span>{info.size_mb} MB · voice works offline</span>}
			</motion.p>
		</div>
		<motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.8, delay: 0.2 }}>
			<RobotStage />
		</motion.div>
	</section>
);
