/**
 * Configure Monaco Editor to run 100% locally / offline using the bundled
 * `monaco-editor` package instead of loading scripts from a remote CDN.
 */
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor";
import editorWorker from "monaco-editor/esm/vs/editor/editor.worker?worker";

let initialized = false;

export function initOfflineMonaco(): void {
  if (initialized) return;
  initialized = true;

  self.MonacoEnvironment = {
    getWorker() {
      return new editorWorker();
    },
  };

  monaco.editor.defineTheme("4son-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "6a737d", fontStyle: "italic" },
      { token: "keyword", foreground: "ff9e64" },
      { token: "string", foreground: "9ece6a" },
      { token: "number", foreground: "bb9af7" },
      { token: "type", foreground: "2ac3de" },
    ],
    colors: {
      "editor.background": "#1f1f1f",
      "editor.foreground": "#eff1f6",
      "editor.lineHighlightBackground": "#2a2a2a",
      "editorLineNumber.foreground": "#5c5c66",
      "editorLineNumber.activeForeground": "#ffa116",
      "editorCursor.foreground": "#ffa116",
      "editor.selectionBackground": "#ffa11633",
      "editorIndentGuide.background1": "#2e2e2e",
      "editorIndentGuide.activeBackground1": "#444444",
    },
  });

  monaco.editor.defineTheme("4son-light", {
    base: "vs",
    inherit: true,
    rules: [],
    colors: {
      "editor.background": "#ffffff",
      "editor.lineHighlightBackground": "#f7f8fa",
      "editorLineNumber.activeForeground": "#d97706",
      "editorCursor.foreground": "#d97706",
    },
  });

  loader.config({ monaco });
}
