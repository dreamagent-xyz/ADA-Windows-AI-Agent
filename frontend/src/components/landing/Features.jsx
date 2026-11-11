import { motion } from "framer-motion";
import { AudioLines, Bot, Ear, HardDrive, Keyboard, Zap } from "lucide-react";
import { LANDING } from "@/constants/testIds";

const FEATURES = [
	{ icon: Keyboard, title: "Ctrl+0 to call, Ctrl+Q to hide", body: "Press Ctrl+0 and ADA pops up and starts listening — it stops when you stop talking, or hold Ctrl+0 as long as you like. Ctrl+Q stops everything and hides ADA so your laptop is back to normal.", span: "lg:col-span-2", color: "#34C759" },
	{ icon: Zap, title: "Does it, doesn't ask", body: "No “are you sure?” pop-ups. Only machine-breaking commands like formatting a drive are silently blocked.", span: "", color: "#FF9F0A" },
	{ icon: Ear, title: "Hybrid hearing", body: "Google speech AI and the built-in Windows recognizer listen together; the best transcript wins.", span: "", color: "#00F0FF" },
	{ icon: AudioLines, title: "Natural offline voice", body: "A friendly young voice generated on your PC by an open-source neural model. Sentences start playing while ADA is still thinking.", span: "lg:col-span-2", color: "#00E5FF" },
	{ icon: Bot, title: "A tiny superhero robot", body: "Pick a red-and-gold armour or a red-and-blue web suit. Its glow turns green while listening and violet while thinking, it gets busy while working and lip-syncs every word. It's small, sits in the corner, and you can drag it anywhere.", span: "lg:col-span-2", color: "#BF5AF2" },
	{ icon: HardDrive, title: "Lives on your PC", body: "Settings, history and the voice model stay on your computer. Starts with Windows from the tray.", span: "", color: "#94A3B8" },
];

export const Features = () => (
	<section className="mx-auto max-w-7xl px-6 py-24 lg:px-10">
		<div className="mb-14 max-w-2xl">
			<p className="mb-3 font-mono text-xs uppercase tracking-[0.2em] text-[#00F0FF]">Under the hood</p>
			<h2 className="font-display text-3xl font-bold tracking-tight text-white sm:text-4xl">Built for speed, not for asking permission.</h2>
		</div>
		<div className="grid gap-4 lg:grid-cols-3">
			{FEATURES.map((f, i) => (
				<motion.div
					key={f.title}
					data-testid={`${LANDING.featureCard}-${i}`}
					initial={{ opacity: 0, y: 16 }}
					whileInView={{ opacity: 1, y: 0 }}
					viewport={{ once: true, margin: "-60px" }}
					transition={{ duration: 0.45, delay: i * 0.05 }}
					className={`relative overflow-hidden rounded-3xl border border-white/[0.08] bg-[#0F121B] p-8 ${f.span}`}
				>
					<div className="absolute -right-10 -top-10 h-40 w-40 rounded-full blur-3xl" style={{ background: `${f.color}22` }} aria-hidden="true" />
					<f.icon size={22} style={{ color: f.color }} />
					<h3 className="mt-6 font-display text-lg font-semibold text-white sm:text-xl">{f.title}</h3>
					<p className="mt-3 max-w-lg text-sm leading-relaxed text-slate-400">{f.body}</p>
				</motion.div>
			))}
		</div>
	</section>
);
