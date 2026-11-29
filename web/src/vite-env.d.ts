/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "mock" uses the built-in fixtures, "real" the Python API; unset picks by build mode. */
  readonly VITE_API?: "mock" | "real";
}
