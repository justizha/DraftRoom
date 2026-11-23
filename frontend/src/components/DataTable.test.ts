import { mount, type VueWrapper } from "@vue/test-utils";
import type { Component } from "vue";
import { describe, expect, it } from "vitest";
import DataTable from "./DataTable.vue";
import type { Column } from "./table";

interface Row {
    name: string;
    games: number;
}

const columns: Column<Row>[] = [
    { key: "name", label: "Name" },
    { key: "games", label: "Games", numeric: true },
];
const rows: Row[] = [
    { name: "b", games: 2 },
    { name: "a", games: 30 },
    { name: "c", games: 10 },
];

function table(extra: Record<string, unknown> = {}) {
    return mount(DataTable as unknown as Component, {
        props: { rows, columns, rowKey: (r: Row) => r.name, ...extra },
    });
}
const names = (wrapper: VueWrapper) =>
    wrapper.findAll("tbody tr").map((tr) => tr.find("td").text());

describe("DataTable", () => {
    it("starts with the chosen column, numbers descending", () => {
        expect(names(table({ initialSort: "games" }))).toEqual(["a", "c", "b"]);
    });

    it("toggles direction when the same header is clicked again", async () => {
        const wrapper = table({ initialSort: "games" });
        await wrapper.findAll("th button")[1]?.trigger("click");
        expect(names(wrapper)).toEqual(["b", "c", "a"]);
    });

    it("sorts text columns ascending when first selected", async () => {
        const wrapper = table({ initialSort: "games" });
        await wrapper.findAll("th button")[0]?.trigger("click");
        expect(names(wrapper)).toEqual(["a", "b", "c"]);
    });

    it("shows a limited number of rows and more on request", async () => {
        const wrapper = table({ initialSort: "games", limit: 2 });
        expect(names(wrapper)).toHaveLength(2);
        expect(wrapper.text()).toContain("Showing 2 of 3");
        await wrapper.find("button.rounded").trigger("click");
        expect(names(wrapper)).toHaveLength(3);
    });

    it("shows the empty text when there are no rows", () => {
        expect(table({ rows: [], emptyText: "Nothing here" }).text()).toContain(
            "Nothing here",
        );
    });
});
