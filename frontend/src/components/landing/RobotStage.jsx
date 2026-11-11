import { useCallback, useEffect, useRef, useState } from "react";
import { Hand, Volume2 } from "lucide-react";
import { LANDING } from "@/constants/testIds";

const STATES = [
	{ id: "idle", label: "Idle", color: "#00F0FF" },
	{ id: "listening", label: "Listening", color: "#34C759" },
	{ id: "thinking", label: "Thinking", color: "#BF5AF2" },
	{ id: "executing", label: "Working", color: "#FF9F0A" },
];

const SUITS = [
	{ id: "ironman", label: "Iron Man suit", colors: ["#B3131C", "#D9A441"] },
	{ id: "spiderman", label: "Spider-Man suit", colors: ["#C4161F", "#1F47A8"] },
];

const SuitChips = ({ suit, ready, onPick }) => (
	<div className="relative mt-5 flex justify-center gap-2">
		{SUITS.map((s) => (
			<button
				key={s.id}
				type="button"
				data-testid={`${LANDING.robotSuitChip}-${s.id}`}
				aria-pressed={suit === s.id}
				onClick={() => onPick(s.id)}
				disabled={!ready}
				className={`flex items-center gap-2 rounded-full border px-3.5 py-1.5 font-mono text-[11px] uppercase tracking-wider transition-[background-color,border-color,color] duration-200 disabled:opacity-40 ${
					suit === s.id ? "border-white/40 bg-white/10 text-white" : "border-white/10 text-slate-400 hover:border-white/30 hover:text-white"
				}`}
			>
				<span className="flex">
					{s.colors.map((c) => (
						<i key={c} className="-ml-0.5 h-2.5 w-2.5 rounded-full first:ml-0" style={{ background: c }} />
					))}
				</span>
				{s.label}
			</button>
		))}
	</div>
);

export const RobotStage = () => {
	const frame = useRef(null);
	const greeting = useRef(null);
	const speakTimer = useRef(null);
	const [ready, setReady] = useState(false);
	const [failed, setFailed] = useState(false);
	const [active, setActive] = useState("idle");
	const [suit, setSuit] = useState("ironman");

	const pickSuit = useCallback((id) => {
		setSuit(id);
		frame.current?.contentWindow?.ADA?.setTheme(id);
		frame.current?.contentWindow?.ADA?.gesture("celebrate");
	}, []);

	useEffect(() => {
		fetch("/avatar-test/greeting.json").then((r) => r.json()).then((g) => (greeting.current = g)).catch(() => {});
		const started = Date.now();
		const t = setInterval(() => {
			const ada = frame.current?.contentWindow?.ADA;
			if (ada && ada.isReady && ada.isReady()) {
				setReady(true);
				clearInterval(t);
			} else if (Date.now() - started > 20000) {
				setFailed(true);
				clearInterval(t);
			}
		}, 300);
		return () => {
			clearInterval(t);
			clearTimeout(speakTimer.current);
		};
	}, []);

	const ada = () => frame.current?.contentWindow?.ADA;

	const setState = useCallback((id) => {
		clearTimeout(speakTimer.current);
		setActive(id);
		ada()?.setState(id);
		if (id === "listening") ada()?.caption("ADA", "I'm listening...", 2500);
	}, []);

	const speak = useCallback(() => {
		const g = greeting.current;
		if (!g || !ada()) return;
		setActive("speaking");
		ada().stopSpeaking();
		g.chunks.forEach((c, i) => ada().speak({ id: "web-demo", seq: c.seq, pcm: c.pcm, text: c.text, last: i === g.chunks.length - 1 }));
		const total = g.chunks.reduce((s, c) => s + (c.pcm.length * 3) / 4 / 2 / g.sampleRate, 0);
		clearTimeout(speakTimer.current);
		speakTimer.current = setTimeout(() => {
			ada()?.setState("idle");
			setActive("idle");
		}, total * 1000 + 4300);
	}, []);

	return (
		<div className="relative">
			<div className="absolute inset-x-6 bottom-10 h-40 rounded-full bg-[#00F0FF]/20 blur-3xl" aria-hidden="true" />
			<div className="relative mx-auto h-[520px] w-full max-w-[360px] overflow-hidden rounded-[28px] border border-white/10 bg-gradient-to-b from-[#121520] to-[#08090E]">
				<div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_85%,rgba(0,240,255,0.12),transparent_60%)]" aria-hidden="true" />
				<iframe
					ref={frame}
					data-testid={LANDING.robotFrame}
					title="ADA 3D robot preview"
					src="/avatar-test/index.html?name=ADA&theme=ironman"
					allow="autoplay"
					className="relative h-full w-full border-0"
				/>
				<span
					data-testid={LANDING.robotStatus}
					className={`absolute left-4 top-4 rounded-full bg-black/50 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-300 backdrop-blur transition-opacity duration-300 ${active === "speaking" ? "opacity-0" : "opacity-100"}`}
				>
					{ready ? "Live 3D preview" : failed ? "Preview unavailable" : "Booting robot..."}
				</span>
			</div>
			<SuitChips suit={suit} ready={ready} onPick={pickSuit} />
			<div className="relative mt-3 flex flex-wrap justify-center gap-2">
				{STATES.map((s) => (
					<button
						key={s.id}
						type="button"
						data-testid={`${LANDING.robotStateChip}-${s.id}`}
						aria-pressed={active === s.id}
						onClick={() => setState(s.id)}
						disabled={!ready}
						className={`flex items-center gap-2 rounded-full border px-3.5 py-1.5 font-mono text-[11px] uppercase tracking-wider transition-[background-color,border-color,color] duration-200 disabled:opacity-40 ${
							active === s.id ? "border-white/40 bg-white/10 text-white" : "border-white/10 text-slate-400 hover:border-white/30 hover:text-white"
						}`}
					>
						<i className="h-2 w-2 rounded-full" style={{ background: s.color, boxShadow: `0 0 10px ${s.color}` }} />
						{s.label}
					</button>
				))}
				<button
					type="button"
					data-testid={LANDING.robotSpeakButton}
					onClick={speak}
					disabled={!ready}
					className={`flex items-center gap-2 rounded-full border px-3.5 py-1.5 font-mono text-[11px] uppercase tracking-wider transition-[background-color,border-color] duration-200 disabled:opacity-40 ${
						active === "speaking" ? "border-[#00E5FF] bg-[#00E5FF]/15 text-white" : "border-[#00E5FF]/40 text-[#7DF9FF] hover:bg-[#00E5FF]/10"
					}`}
				>
					<Volume2 size={13} /> Hear voice
				</button>
				<button
					type="button"
					data-testid={LANDING.robotWaveButton}
					onClick={() => ada()?.gesture("wave")}
					disabled={!ready}
					className="flex items-center gap-2 rounded-full border border-white/10 px-3.5 py-1.5 font-mono text-[11px] uppercase tracking-wider text-slate-400 transition-[border-color,color] duration-200 hover:border-white/30 hover:text-white disabled:opacity-40"
				>
					<Hand size={13} /> Wave
				</button>
			</div>
		</div>
	);
};
