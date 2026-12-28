const test = require("node:test");
const assert = require("node:assert/strict");
const { copyEquipmentTag, SUCCESS_MS, ERROR_MS } = require("../static/copy-tag.js");

function makeRow(tag) {
  const feedback = {
    textContent: "",
    className: "copy-feedback",
    hidden: true,
  };
  const container = {
    querySelector(selector) {
      return selector === ".copy-feedback" ? feedback : null;
    },
  };
  const button = {
    textContent: "Copy",
    getAttribute(name) {
      return name === "data-tag" ? tag : null;
    },
    closest(selector) {
      return selector === ".copy-control" ? container : null;
    },
  };
  return { button, feedback };
}

function withFakeTimers(fn) {
  const realSetTimeout = global.setTimeout;
  const realClearTimeout = global.clearTimeout;
  let nextId = 1;
  const scheduled = new Map();

  global.setTimeout = (cb, ms) => {
    const id = nextId++;
    scheduled.set(id, { cb, ms });
    return id;
  };
  global.clearTimeout = (id) => {
    scheduled.delete(id);
  };

  const flush = (id) => {
    const entry = scheduled.get(id);
    if (!entry) return;
    scheduled.delete(id);
    entry.cb();
  };

  return Promise.resolve()
    .then(() => fn({ scheduled, flush }))
    .finally(() => {
      global.setTimeout = realSetTimeout;
      global.clearTimeout = realClearTimeout;
    });
}

test("copies exact equipment tag and shows brief success feedback", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const row = makeRow("CAM-01");
    const copied = [];
    const clipboard = {
      async writeText(value) {
        copied.push(value);
      },
    };

    const ok = await copyEquipmentTag(row.button, clipboard);

    assert.equal(ok, true);
    assert.deepEqual(copied, ["CAM-01"]);
    assert.equal(row.button.textContent, "Copied");
    assert.equal(row.feedback.textContent, "Copied CAM-01");
    assert.equal(row.feedback.className, "copy-feedback notice");
    assert.equal(row.feedback.hidden, false);

    assert.equal(scheduled.size, 1);
    const [[timerId, entry]] = scheduled.entries();
    assert.equal(entry.ms, SUCCESS_MS);

    flush(timerId);
    assert.equal(row.button.textContent, "Copy");
    assert.equal(row.feedback.textContent, "");
    assert.equal(row.feedback.className, "copy-feedback");
    assert.equal(row.feedback.hidden, true);
  });
});

test("shows error feedback when clipboard write rejects", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const row = makeRow("TRP-02");
    const clipboard = {
      async writeText() {
        throw new Error("Permission denied");
      },
    };

    const ok = await copyEquipmentTag(row.button, clipboard);

    assert.equal(ok, false);
    assert.equal(row.button.textContent, "Copy");
    assert.match(row.feedback.textContent, /Copy failed/);
    assert.equal(row.feedback.className, "copy-feedback error");
    assert.equal(row.feedback.hidden, false);

    const [[timerId, entry]] = scheduled.entries();
    assert.equal(entry.ms, ERROR_MS);

    flush(timerId);
    assert.equal(row.feedback.textContent, "");
    assert.equal(row.feedback.hidden, true);
  });
});

test("shows error feedback when clipboard API is unavailable", async () => {
  await withFakeTimers(async () => {
    const row = makeRow("AMP-03");

    const ok = await copyEquipmentTag(row.button, null);

    assert.equal(ok, false);
    assert.equal(row.button.textContent, "Copy");
    assert.match(row.feedback.textContent, /Clipboard unavailable/);
    assert.equal(row.feedback.className, "copy-feedback error");
    assert.equal(row.feedback.hidden, false);
  });
});

test("shows error feedback when equipment tag is missing", async () => {
  await withFakeTimers(async () => {
    const row = makeRow("");
    let called = false;
    const clipboard = {
      async writeText() {
        called = true;
      },
    };

    const ok = await copyEquipmentTag(row.button, clipboard);

    assert.equal(ok, false);
    assert.equal(called, false);
    assert.match(row.feedback.textContent, /Tag unavailable/);
    assert.equal(row.feedback.className, "copy-feedback error");
    assert.equal(row.feedback.hidden, false);
  });
});

test("keeps feedback and timers independent across equipment rows", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const rowA = makeRow("CAM-01");
    const rowB = makeRow("LAB-99");

    await copyEquipmentTag(rowA.button, { async writeText() {} });
    await copyEquipmentTag(rowB.button, {
      async writeText() {
        throw new Error("denied");
      },
    });

    assert.equal(rowA.button.textContent, "Copied");
    assert.equal(rowA.feedback.textContent, "Copied CAM-01");
    assert.equal(rowA.feedback.className, "copy-feedback notice");

    assert.equal(rowB.button.textContent, "Copy");
    assert.match(rowB.feedback.textContent, /Copy failed/);
    assert.equal(rowB.feedback.className, "copy-feedback error");

    const [timerA] = scheduled.keys();
    flush(timerA);

    // Clearing row A does not affect row B.
    assert.equal(rowA.feedback.hidden, true);
    assert.equal(rowA.button.textContent, "Copy");
    assert.equal(rowB.feedback.hidden, false);
    assert.match(rowB.feedback.textContent, /Copy failed/);
  });
});

test("resets prior timer when clicking the same row twice", async () => {
  await withFakeTimers(async ({ scheduled }) => {
    const row = makeRow("CAM-01");
    const clipboard = { async writeText() {} };

    await copyEquipmentTag(row.button, clipboard);
    assert.equal(scheduled.size, 1);
    const [firstTimer] = scheduled.keys();

    await copyEquipmentTag(row.button, clipboard);
    assert.equal(scheduled.size, 1);
    assert.equal(scheduled.has(firstTimer), false);
  });
});
