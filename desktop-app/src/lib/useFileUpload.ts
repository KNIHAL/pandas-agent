import { useCallback, useState } from "react";
import {
  describeError,
  uploadFile,
  UploadConflictError,
  type UploadResult,
} from "./dataApi";

export type UploadState =
  | { status: "idle" }
  | { status: "uploading"; name: string; percent: number }
  | { status: "conflict"; file: File }
  | { status: "error"; message: string };

/** One-at-a-time file upload with progress, overwrite confirmation and errors. */
export function useFileUpload(onSaved: (result: UploadResult) => void) {
  const [state, setState] = useState<UploadState>({ status: "idle" });

  const run = useCallback(
    async (file: File, overwrite: boolean) => {
      setState({ status: "uploading", name: file.name, percent: 0 });
      try {
        const result = await uploadFile(file, {
          overwrite,
          onProgress: (percent) => setState({ status: "uploading", name: file.name, percent }),
        });
        setState({ status: "idle" });
        onSaved(result);
      } catch (e) {
        setState(
          e instanceof UploadConflictError
            ? { status: "conflict", file }
            : { status: "error", message: describeError(e) },
        );
      }
    },
    [onSaved],
  );

  return {
    state,
    start: (file: File) => run(file, false),
    replace: () => {
      if (state.status === "conflict") run(state.file, true);
    },
    dismiss: () => setState({ status: "idle" }),
  };
}
