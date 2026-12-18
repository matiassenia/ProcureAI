import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";
import { Auth } from "./components/Auth";

ReactDOM.createRoot(document.getElementById("root")!).render(<React.StrictMode><Auth><App /></Auth></React.StrictMode>);
