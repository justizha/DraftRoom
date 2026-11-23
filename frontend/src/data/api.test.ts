import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, getHealth, getHeroRank, getProStats } from "./api";

const fetchMock = vi.fn();

beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
});

const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
    });

const heroRank = {
    fetched_at: "2026-11-07T10:00:00+00:00",
    params: { days: "7", rank: "mythic" },
    skipped: [],
    heroes: [
        { id: 88, name: "Masha", pick: 0.3755, win: 60.3844, ban: 20.3138 },
    ],
};

describe("requests", () => {
    it("builds the URL from the filters and returns validated data", async () => {
        fetchMock.mockResolvedValue(json(heroRank));
        const result = await getHeroRank("7", "mythic");
        expect(fetchMock.mock.calls[0]?.[0]).toBe(
            "http://127.0.0.1:8000/api/hero-rank?days=7&rank=mythic",
        );
        expect(result.heroes[0]?.name).toBe("Masha");
    });

    it("puts the league in the path", async () => {
        fetchMock.mockResolvedValue(
            json({
                league: "id",
                matches: 1,
                games: 1,
                heroes: [],
                team_heroes: [],
                player_heroes: [],
            }),
        );
        await getProStats("id");
        expect(fetchMock.mock.calls[0]?.[0]).toBe(
            "http://127.0.0.1:8000/api/esports/id/pro-stats",
        );
    });
});

describe("errors", () => {
    it("turns a 404 into an ApiError carrying the backend message", async () => {
        fetchMock.mockResolvedValue(
            json(
                {
                    detail: "No pro match data for my. Run: mlbb-stats sync-matches --league my",
                },
                404,
            ),
        );
        await expect(getProStats("my")).rejects.toMatchObject({
            kind: "http",
            status: 404,
            message:
                "No pro match data for my. Run: mlbb-stats sync-matches --league my",
        });
    });

    it("reads the message out of a 422 list", async () => {
        fetchMock.mockResolvedValue(
            json({ detail: [{ msg: "rank must be one of [...]" }] }, 422),
        );
        await expect(getHeroRank("7", "bronze")).rejects.toThrow(
            "rank must be one of [...]",
        );
    });

    it("explains how to start the backend when it cannot be reached", async () => {
        fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
        const error = await getHealth().catch((e: unknown) => e);
        expect(error).toBeInstanceOf(ApiError);
        expect((error as ApiError).kind).toBe("network");
        expect((error as ApiError).message).toContain("mlbb-stats serve");
    });

    it("passes a cancelled request through untouched", async () => {
        fetchMock.mockRejectedValue(
            Object.assign(new Error("aborted"), { name: "AbortError" }),
        );
        const error = await getHealth().catch((e: unknown) => e);
        expect(error).not.toBeInstanceOf(ApiError);
        expect((error as Error).name).toBe("AbortError");
    });

    it("rejects a response in an unexpected shape", async () => {
        vi.spyOn(console, "error").mockImplementation(() => {});
        fetchMock.mockResolvedValue(json({ status: "ok" }));
        await expect(getHealth()).rejects.toMatchObject({ kind: "shape" });
    });
});
