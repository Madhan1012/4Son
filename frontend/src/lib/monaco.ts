/**
 * Tree-shaken, 100% offline Monaco Editor loader.
 * Loads ONLY Monaco core editor features + strictly our 4 supported languages
 * (Python, C, Rust, Java), skipping 65+ unused languages and heavy web workers.
 */
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/esm/vs/editor/editor.api";
import "monaco-editor/esm/vs/editor/edcore.main";
import "monaco-editor/esm/vs/basic-languages/python/python.contribution";
import "monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution";
import "monaco-editor/esm/vs/basic-languages/rust/rust.contribution";
import "monaco-editor/esm/vs/basic-languages/java/java.contribution";
import "monaco-editor/esm/vs/basic-languages/sql/sql.contribution";
import "monaco-editor/esm/vs/basic-languages/shell/shell.contribution";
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

  monaco.editor.defineTheme("4son-oled", {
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
      "editor.background": "#000000",
      "editor.foreground": "#f4f4f6",
      "editor.lineHighlightBackground": "#111114",
      "editorLineNumber.foreground": "#52525b",
      "editorLineNumber.activeForeground": "#ffa116",
      "editorCursor.foreground": "#ffa116",
      "editor.selectionBackground": "#ffa11633",
      "editorIndentGuide.background1": "#1c1c21",
      "editorIndentGuide.activeBackground1": "#3f3f46",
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
