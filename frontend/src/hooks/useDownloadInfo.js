import { useEffect, useState } from "react";
import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const DOWNLOAD_URL = `${API}/download/windows`;

export function useDownloadInfo() {
	const [info, setInfo] = useState(null);
	useEffect(() => {
		axios
			.get(`${API}/download/info`)
			.then((r) => setInfo(r.data))
			.catch(() => setInfo({ available: false }));
	}, []);
	return info;
}
