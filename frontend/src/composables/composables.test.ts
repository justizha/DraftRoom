import { effectScope, nextTick, ref } from "vue";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../data/api";
import { useLoad } from "./useLoad";
import { usePref } from "./usePref";

describe("useLoad", () => {
    it("loads data", async () => {
        const scope = effectScope();
        const state = scope.run(() => useLoad(() => Promise.resolve("hello")))!;
        await vi.waitFor(() => expect(state.data.value).toBe("hello"));
        expect(state.loading.value).toBe(false);
        expect(state.error.value).toBeNull();
        scope.stop();
    });

    it("reports the message of an API error", async () => {
        const scope = effectScope();
        const state = scope.run(() =>
            useLoad(() =>
                Promise.reject(new ApiError("http", "No data yet", 404)),
            ),
        )!;
        await vi.waitFor(() => expect(state.error.value).toBe("No data yet"));
        expect(state.data.value).toBeNull();
        scope.stop();
    });

    it("ignores a slow answer that a newer request replaced", async () => {
        const id = ref(1);
        const resolvers: Record<number, (value: string) => void> = {};
        const scope = effectScope();
        const state = scope.run(() =>
            useLoad(
                () =>
                    new Promise<string>((resolve) => {
                        resolvers[id.value] = resolve;
                    }),
            ),
        )!;

        id.value = 2;
        await nextTick();
        resolvers[2]?.("second");
        resolvers[1]?.("first"); // late answer from the cancelled request
        await vi.waitFor(() => expect(state.data.value).toBe("second"));
        expect(state.data.value).toBe("second");
        scope.stop();
    });
});

describe("usePref", () => {
    it("starts from the fallback and remembers changes", async () => {
        localStorage.clear();
        const choice = usePref("test.choice", "a", ["a", "b"] as const);
        expect(choice.value).toBe("a");
        choice.value = "b";
        await nextTick();
        expect(usePref("test.choice", "a", ["a", "b"] as const).value).toBe(
            "b",
        );
    });

    it("falls back when the stored value is no longer allowed", () => {
        localStorage.setItem("draftroom:test.old", JSON.stringify("gone"));
        expect(usePref("test.old", "a", ["a", "b"] as const).value).toBe("a");
    });
});
