/**
 * ChannelsPanel.test.tsx — manual create-flow default enablement.
 *
 * Regression test for the "channel born disabled" bug: the create drawer's
 * enable switch used to default OFF while the server-side create always
 * writes enabled=1. Saving then fired a follow-up PATCH {enabled: false},
 * producing a born-disabled row (created_at == updated_at) with no warning —
 * the bot looked "muted" from then on.
 *
 * Contract under test:
 *   - create drawer opens with the enable switch ON
 *   - saving a new channel sends exactly one POST (no PATCH churn)
 */

import "@testing-library/jest-dom/vitest";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

vi.mock("../../../api/request", () => ({
  request: vi.fn(),
}));

import { request } from "../../../api/request";
import ChannelsPanel from "./ChannelsPanel";

const api = vi.mocked(request, true);

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  // GET list -> empty; POST create -> server-echoed row with enabled=1
  api.mockImplementation(async (_url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      return { id: "c1", kind: "mqtt", name: "mqtt", enabled: true };
    }
    return [];
  });
});

describe("<ChannelsPanel /> create-flow default", () => {
  it.each([undefined, false, true])(
    "preserves plugin switch values and defaults (%s)",
    async (saved) => {
      const row = { id: "a1", kind: "acme", name: "acme", enabled: true };
      api.mockImplementation(async (url, init) => {
        if (url.endsWith("/plugin-kinds"))
          return [
            {
              kind: "acme",
              label: "Acme",
              icon: "",
              intro_url: "https://example.com/plugin-config",
              plugin_id: "acme-plugin",
              description: "Acme description",
              fields: [
                {
                  name: "stream",
                  label: "Stream",
                  type: "switch",
                  defaultValue: false,
                  legacyDefaultValue: true,
                  helpKey: "Stream help",
                },
              ],
            },
          ];
        if (init?.method === "PATCH") return row;
        if (url.endsWith("/a1"))
          return {
            ...row,
            config: saved === undefined ? {} : { stream: saved },
          };
        return [row];
      });
      render(<ChannelsPanel agentId="ag1" />);
      await userEvent.click(await screen.findByText("Acme"));
      expect(screen.queryByText("Stream help")).not.toBeInTheDocument();
      await userEvent.hover(
        await screen.findByRole("img", { name: "Stream: ?" }),
      );
      expect(await screen.findByRole("tooltip")).toHaveTextContent(
        "Stream help",
      );
      expect(screen.getAllByText("Acme description")).toHaveLength(2);
      expect(
        screen.getByRole("link", { name: /channels.viewPluginConfig/ }),
      ).toHaveAttribute("href", "https://example.com/plugin-config");
      expect(
        screen.queryByRole("link", { name: /channels.getCredentials/ }),
      ).not.toBeInTheDocument();
      expect(await screen.findByLabelText("Stream")).toHaveAttribute(
        "aria-checked",
        String(saved ?? true),
      );
      await userEvent.click(
        screen.getByRole("button", { name: "common.save" }),
      );
      await waitFor(() => {
        const patch = api.mock.calls.find(
          ([, init]) => init?.method === "PATCH",
        );
        expect(patch).toBeDefined();
        expect(JSON.parse(String(patch![1]!.body)).config.stream).toBe(
          saved ?? true,
        );
      });
    },
  );

  it("uses plugin defaults when creating a channel", async () => {
    api.mockImplementation(async (url, init) => {
      if (url.endsWith("/plugin-kinds"))
        return [
          {
            kind: "acme",
            label: "Acme",
            icon: "",
            intro_url: "",
            plugin_id: "acme-plugin",
            fields: [
              {
                name: "stream",
                label: "Stream",
                type: "switch",
                defaultValue: false,
                legacyDefaultValue: true,
              },
              { name: "limit", label: "Limit", type: "text", defaultValue: 0 },
            ],
          },
        ];
      if (init?.method === "POST")
        return { id: "a1", kind: "acme", name: "acme", enabled: true };
      return [];
    });
    render(<ChannelsPanel agentId="ag1" />);
    await userEvent.click((await screen.findAllByText("Acme"))[0]);
    expect(await screen.findByLabelText("Stream")).toHaveAttribute(
      "aria-checked",
      "false",
    );
    expect(await screen.findByLabelText("Limit")).toHaveValue("0");
  });
  it("renders QQ credentials before the group chat policy", async () => {
    const row = {
      id: "qq-channel-1",
      kind: "qq",
      name: "qq",
      enabled: true,
    };
    api.mockImplementation(async (url) => {
      if (url.endsWith("/qq-channel-1")) {
        return {
          ...row,
          config: { app_id: "1905353226", secret: "test-secret" },
        };
      }
      return [row];
    });

    render(<ChannelsPanel agentId="ag1" />);
    await userEvent.click((await screen.findAllByText("channels.label_qq"))[0]);

    const channelType = await screen.findByText("channels.channelType");
    const channelId = screen.getByText("Channel ID");
    const appId = screen.getByText("App ID");
    const appSecret = screen.getByText("App Secret");
    const displaySettings = screen.getByText("channels.channelSettings");
    const groupPolicy = screen.getByText("channels.qqGroupPolicyTitle");
    const expectBefore = (first: Element, second: Element) => {
      expect(
        first.compareDocumentPosition(second) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    };

    expectBefore(channelType, channelId);
    expectBefore(channelId, appId);
    expectBefore(appId, appSecret);
    expectBefore(appSecret, displaySettings);
    expectBefore(displaySettings, groupPolicy);
  });

  async function openQqEditDrawer(groupContext?: Record<string, unknown>) {
    const row = { id: "qq-policy", kind: "qq", name: "qq", enabled: true };
    api.mockImplementation(async (url, init) => {
      if (init?.method === "PATCH") return row;
      if (url.endsWith("/qq-policy")) {
        return {
          ...row,
          config: {
            app_id: "offline-app",
            secret: "offline-secret",
            group_context: groupContext,
          },
        };
      }
      return [row];
    });
    render(<ChannelsPanel agentId="ag1" />);
    await userEvent.click((await screen.findAllByText("channels.label_qq"))[0]);
  }

  it.each([undefined, true, false])(
    "round-trips QQ command protection %s and the owner allowlist",
    async (ownerOnly) => {
      await openQqEditDrawer({
        enabled: true,
        owner_ids: ["owner-1"],
        ...(ownerOnly === undefined ? {} : { owner_commands_only: ownerOnly }),
      });
      const toggle = await screen.findByLabelText(
        "channels.qqGroupOwnerCommandsOnly",
      );
      await waitFor(() => {
        expect(toggle.getAttribute("aria-checked")).toBe(
          String(ownerOnly ?? true),
        );
        expect(screen.getByText("owner-1")).toBeInTheDocument();
      });
      const owners = screen.getByRole("combobox", {
        name: "channels.qqGroupOwnerIds",
      });
      if (ownerOnly === false) expect(owners).toBeDisabled();
      else expect(owners).toBeEnabled();
      await userEvent.click(
        screen.getByRole("button", { name: "common.save" }),
      );
      await waitFor(() => {
        const patch = api.mock.calls.find(
          ([, init]) => init?.method === "PATCH",
        );
        expect(patch).toBeDefined();
        expect(
          JSON.parse(String(patch![1]!.body)).config.group_context,
        ).toMatchObject({
          enabled: true,
          owner_commands_only: ownerOnly ?? true,
          owner_ids: ["owner-1"],
        });
      });
    },
  );

  it("keeps the shared allowlist enabled when only tool protection is on", async () => {
    await openQqEditDrawer({
      enabled: true,
      owner_commands_only: false,
      owner_tools_only: true,
      owner_ids: ["owner-1"],
    });
    const owners = await screen.findByRole("combobox", {
      name: "channels.qqGroupOwnerIds",
    });
    expect(owners).toBeEnabled();
    await userEvent.click(
      screen.getByLabelText("channels.qqGroupOwnerToolsOnly"),
    );
    expect(owners).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "common.save" }));
    await waitFor(() => {
      const patch = api.mock.calls.find(([, init]) => init?.method === "PATCH");
      expect(
        JSON.parse(String(patch![1]!.body)).config.group_context,
      ).toMatchObject({
        owner_commands_only: false,
        owner_tools_only: false,
        owner_ids: ["owner-1"],
      });
    });
  });

  it("enables tool protection for new QQ channels", async () => {
    render(<ChannelsPanel agentId="ag1" />);
    await userEvent.click((await screen.findAllByText("channels.label_qq"))[0]);
    expect(
      await screen.findByLabelText("channels.qqGroupOwnerToolsOnly"),
    ).toBeChecked();
  });

  it("hides QQ command controls while group context is off", async () => {
    await openQqEditDrawer({ enabled: false, owner_ids: ["stored-owner"] });
    expect(
      screen.queryByLabelText("channels.qqGroupOwnerCommandsOnly"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByLabelText("channels.qqGroupOwnerToolsOnly"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("combobox", { name: "channels.qqGroupOwnerIds" }),
    ).not.toBeInTheDocument();

    await userEvent.click(
      screen.getByLabelText("channels.qqGroupContextEnabled"),
    );
    const toggle = await screen.findByLabelText(
      "channels.qqGroupOwnerCommandsOnly",
    );
    expect(toggle).toBeChecked();
    expect(await screen.findByText("stored-owner")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "common.save" }));
    await waitFor(() => {
      const patch = api.mock.calls.find(([, init]) => init?.method === "PATCH");
      expect(patch).toBeDefined();
      expect(
        JSON.parse(String(patch![1]!.body)).config.group_context,
      ).toMatchObject({
        enabled: true,
        owner_commands_only: true,
        owner_ids: ["stored-owner"],
      });
    });
  });

  it("edits a CLI-created QQ channel whose secret is stored as client_secret", async () => {
    const row = {
      id: "qq-channel-2",
      kind: "qq",
      name: "qq",
      enabled: true,
    };
    api.mockImplementation(async (url, init) => {
      if (init?.method === "PATCH") return row;
      if (url.endsWith("/qq-channel-2")) {
        return {
          ...row,
          config: { app_id: "1905353226" },
          secrets_set: ["client_secret"],
        };
      }
      return [row];
    });

    render(<ChannelsPanel agentId="ag1" />);
    await userEvent.click((await screen.findAllByText("channels.label_qq"))[0]);

    const appSecret = await screen.findByLabelText(/App Secret/i);
    expect(appSecret).toHaveAttribute("placeholder", "common.unchanged");
    await userEvent.click(screen.getByRole("button", { name: "common.save" }));

    await waitFor(() => {
      const patch = api.mock.calls.find(([, init]) => init?.method === "PATCH");
      expect(patch).toBeDefined();
      const config = JSON.parse(String(patch![1]!.body)).config;
      expect(config).toMatchObject({ app_id: "1905353226" });
      expect(config).not.toHaveProperty("secret");
      expect(config).not.toHaveProperty("client_secret");
    });
  });

  async function openMqttCreateDrawer() {
    render(<ChannelsPanel agentId="ag1" />);
    // mqtt has no quick-config path -> clicking its card opens the
    // manual create drawer directly.
    const card = (await screen.findAllByText("channels.label_mqtt"))[0];
    await userEvent.click(card);
  }

  it("opens the create drawer with the enable switch ON", async () => {
    await openMqttCreateDrawer();

    // the drawer's "Enable channel" switch (Form.Item wires label<->control)
    const sw = await screen.findByLabelText("channels.enableChannel");
    expect(sw.getAttribute("aria-checked")).toBe("true");
  });

  it("saves a new channel with a single POST and no follow-up PATCH", async () => {
    await openMqttCreateDrawer();

    await userEvent.type(
      await screen.findByLabelText(/Broker Host/i),
      "mqtt.example.com",
    );
    await userEvent.click(screen.getByRole("button", { name: "common.save" }));

    await waitFor(() => {
      const post = api.mock.calls.find(
        ([, init]) => (init as RequestInit | undefined)?.method === "POST",
      );
      expect(post).toBeDefined();
    });

    // server echoes the created row, enabled=1 == requested true ->
    // the "align enablement" PATCH must NOT fire
    const patch = api.mock.calls.find(
      ([, init]) => (init as RequestInit | undefined)?.method === "PATCH",
    );
    expect(patch).toBeUndefined();

    const [, init] = api.mock.calls.find(
      ([, i]) => (i as RequestInit | undefined)?.method === "POST",
    ) as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({
      kind: "mqtt",
      name: "mqtt",
      config: expect.objectContaining({
        host: "mqtt.example.com",
      }),
    });
  });
  it("still honors a deliberate opt-out: unchecking fires the alignment PATCH", async () => {
    await openMqttCreateDrawer();

    await userEvent.type(
      await screen.findByLabelText(/Broker Host/i),
      "mqtt.example.com",
    );
    // user explicitly turns the switch off before saving
    await userEvent.click(screen.getByLabelText("channels.enableChannel"));
    await userEvent.click(screen.getByRole("button", { name: "common.save" }));

    await waitFor(() => {
      const patch = api.mock.calls.find(
        ([, init]) => (init as RequestInit | undefined)?.method === "PATCH",
      );
      expect(patch).toBeDefined();
      expect(String((patch![1] as RequestInit).body)).toBe(
        JSON.stringify({ enabled: false }),
      );
    });
  });
});
