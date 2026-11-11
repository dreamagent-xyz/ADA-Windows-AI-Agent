import { motion } from "framer-motion";
import { AppWindow, FolderSearch, MessageCircle, MessageSquareText, PlayCircle, Search } from "lucide-react";
import { LANDING } from "@/constants/testIds";

const COMMANDS = [
	{ icon: MessageCircle, say: "Open WhatsApp, search for Ghar and send Hello", does: "Opens WhatsApp Desktop, finds the chat, types and sends — in one go." },
	{ icon: PlayCircle, say: "Play lofi beats on YouTube", does: "Finds the top video and starts playing it in your browser." },
	{ icon: AppWindow, say: "Open Notepad", does: "Common commands run instantly, without even waiting for the AI." },
	{ icon: Search, say: "Search Flipkart for running shoes", does: "Opens the results page on the site you asked for." },
	{ icon: FolderSearch, say: "Find my PDFs from Downloads and open the latest", does: "Searches your files and opens them with the right app." },
	{ icon: MessageSquareText, say: "What's the difference between RAM and storage?", does: "Questions get a short, friendly spoken answer." },
];

export const Commands = () => (
	<section id="demo" className="mx-auto max-w-7xl px-6 py-24 lg:px-10">
		<div className="mb-14 max-w-2xl">
			<p className="mb-3 font-mono text-xs uppercase tracking-[0.2em] text-[#BF5AF2]">Say it · it's done</p>
			<h2 className="font-display text-3xl font-bold tracking-tight text-white sm:text-4xl">Talk like you would to a friend sitting at your laptop.</h2>
		</div>
		<div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
			{COMMANDS.map((c, i) => (
				<motion.article
					key={c.say}
					data-testid={`${LANDING.commandCard}-${i}`}
					initial={{ opacity: 0, y: 16 }}
					whileInView={{ opacity: 1, y: 0 }}
					viewport={{ once: true, margin: "-60px" }}
					transition={{ duration: 0.45, delay: i * 0.06 }}
					className="group rounded-2xl border border-white/[0.08] bg-[#121520] p-6 transition-[border-color,transform] duration-300 hover:-translate-y-1 hover:border-[#00F0FF]/40"
				>
					<c.icon size={20} className="text-[#00F0FF]" />
					<p className="mt-5 font-display text-lg font-semibold leading-snug text-white">“{c.say}”</p>
					<p className="mt-3 text-sm leading-relaxed text-slate-400">{c.does}</p>
				</motion.article>
			))}
		</div>
	</section>
);
