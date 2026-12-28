const test = require("node:test");
const assert = require("node:assert/strict");
const {
  copyEquipmentTag,
  copyEquipmentLocation,
  copyLoanDueDate,
  SUCCESS_MS,
  ERROR_MS,
} = require("../static/copy-tag.js");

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

function makeLocationRow(location) {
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
    textContent: "Copy Location",
    getAttribute(name) {
      return name === "data-location" ? location : null;
    },
    closest(selector) {
      return selector === ".copy-control" ? container : null;
    },
  };
  return { button, feedback };
}

test("copies exact room and shelf location and restores button label", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const row = makeLocationRow("Lab A · Shelf 2");
    const copied = [];
    const ok = await copyEquipmentLocation(row.button, {
      async writeText(value) {
        copied.push(value);
      },
    });

    assert.equal(ok, true);
    assert.deepEqual(copied, ["Lab A · Shelf 2"]);
    assert.equal(row.button.textContent, "Copied");
    assert.equal(row.feedback.textContent, "Copied Lab A · Shelf 2");
    assert.equal(row.feedback.className, "copy-feedback notice");
    assert.equal(row.feedback.hidden, false);

    const [[timerId, entry]] = scheduled.entries();
    assert.equal(entry.ms, SUCCESS_MS);
    flush(timerId);
    assert.equal(row.button.textContent, "Copy Location");
    assert.equal(row.feedback.textContent, "");
    assert.equal(row.feedback.hidden, true);
  });
});

test("copies exact room-only location", async () => {
  await withFakeTimers(async () => {
    const row = makeLocationRow("Studio 1");
    const copied = [];
    const ok = await copyEquipmentLocation(row.button, {
      async writeText(value) {
        copied.push(value);
      },
    });

    assert.equal(ok, true);
    assert.deepEqual(copied, ["Studio 1"]);
    assert.equal(row.feedback.textContent, "Copied Studio 1");
  });
});

test("handles missing or whitespace-only location gracefully", async () => {
  for (const value of [null, "", "   "]) {
    await withFakeTimers(async () => {
      const row = makeLocationRow(value);
      let called = false;
      const ok = await copyEquipmentLocation(row.button, {
        async writeText() {
          called = true;
        },
      });

      assert.equal(ok, false);
      assert.equal(called, false);
      assert.equal(row.button.textContent, "Copy Location");
      assert.match(row.feedback.textContent, /Location unavailable/);
      assert.equal(row.feedback.className, "copy-feedback error");
      assert.equal(row.feedback.hidden, false);
    });
  }
});

test("shows error feedback when location clipboard write rejects", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const row = makeLocationRow("Lab A · Shelf 2");
    const ok = await copyEquipmentLocation(row.button, {
      async writeText() {
        throw new Error("Permission denied");
      },
    });

    assert.equal(ok, false);
    assert.equal(row.button.textContent, "Copy Location");
    assert.match(row.feedback.textContent, /Copy failed/);
    assert.match(row.feedback.textContent, /location/);
    assert.equal(row.feedback.className, "copy-feedback error");
    assert.equal(row.feedback.hidden, false);

    const [[timerId, entry]] = scheduled.entries();
    assert.equal(entry.ms, ERROR_MS);
    flush(timerId);
    assert.equal(row.feedback.hidden, true);
  });
});

test("shows error feedback when clipboard API is unavailable for location", async () => {
  await withFakeTimers(async () => {
    const row = makeLocationRow("Lab A");
    const ok = await copyEquipmentLocation(row.button, null);

    assert.equal(ok, false);
    assert.equal(row.button.textContent, "Copy Location");
    assert.match(row.feedback.textContent, /Clipboard unavailable/);
    assert.equal(row.feedback.className, "copy-feedback error");
    assert.equal(row.feedback.hidden, false);
  });
});

test("keeps tag and location feedback independent on repeated clicks", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const tagRow = makeRow("CAM-01");
    const locationRow = makeLocationRow("Lab A · Shelf 2");
    const clipboard = { async writeText() {} };

    await copyEquipmentTag(tagRow.button, clipboard);
    await copyEquipmentLocation(locationRow.button, clipboard);
    await copyEquipmentLocation(locationRow.button, clipboard);

    assert.equal(scheduled.size, 2);
    const [tagTimer] = scheduled.keys();
    flush(tagTimer);

    assert.equal(tagRow.button.textContent, "Copy");
    assert.equal(tagRow.feedback.hidden, true);
    assert.equal(locationRow.button.textContent, "Copied");
    assert.equal(locationRow.feedback.hidden, false);
    assert.equal(locationRow.feedback.textContent, "Copied Lab A · Shelf 2");
  });
});

function makeDueDateRow(due) {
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
    textContent: "Copy Due Date",
    getAttribute(name) {
      return name === "data-due-date" ? due : null;
    },
    closest(selector) {
      return selector === ".copy-control" ? container : null;
    },
  };
  return { button, feedback };
}

test("copies exact loan due date and restores original button label", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const row = makeDueDateRow("2026-12-31");
    const copied = [];
    const ok = await copyLoanDueDate(row.button, {
      async writeText(value) {
        copied.push(value);
      },
    });

    assert.equal(ok, true);
    assert.deepEqual(copied, ["2026-12-31"]);
    assert.equal(row.button.textContent, "Copied");
    assert.equal(row.feedback.textContent, "Copied 2026-12-31");
    assert.equal(row.feedback.className, "copy-feedback notice");
    assert.equal(row.feedback.hidden, false);

    const [[timerId, entry]] = scheduled.entries();
    assert.equal(entry.ms, SUCCESS_MS);
    flush(timerId);
    assert.equal(row.button.textContent, "Copy Due Date");
    assert.equal(row.feedback.textContent, "");
    assert.equal(row.feedback.hidden, true);
  });
});

test("handles missing or whitespace-only loan due dates gracefully", async () => {
  for (const value of [null, "", "   "]) {
    await withFakeTimers(async () => {
      const row = makeDueDateRow(value);
      let called = false;
      const ok = await copyLoanDueDate(row.button, {
        async writeText() {
          called = true;
        },
      });

      assert.equal(ok, false);
      assert.equal(called, false);
      assert.equal(row.button.textContent, "Copy Due Date");
      assert.match(row.feedback.textContent, /Due date unavailable/);
      assert.equal(row.feedback.className, "copy-feedback error");
      assert.equal(row.feedback.hidden, false);
    });
  }
});

test("shows error feedback when due date clipboard write rejects or is unavailable", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const row = makeDueDateRow("2026-12-31");
    const ok = await copyLoanDueDate(row.button, {
      async writeText() {
        throw new Error("Permission denied");
      },
    });

    assert.equal(ok, false);
    assert.equal(row.button.textContent, "Copy Due Date");
    assert.match(row.feedback.textContent, /Copy failed/);
    assert.match(row.feedback.textContent, /due date/);
    assert.equal(row.feedback.className, "copy-feedback error");
    assert.equal(row.feedback.hidden, false);

    const [[timerId, entry]] = scheduled.entries();
    assert.equal(entry.ms, ERROR_MS);
    flush(timerId);
    assert.equal(row.feedback.hidden, true);
  });

  await withFakeTimers(async () => {
    const row = makeDueDateRow("2026-12-31");
    const ok = await copyLoanDueDate(row.button, null);
    assert.equal(ok, false);
    assert.match(row.feedback.textContent, /Clipboard unavailable/);
    assert.equal(row.feedback.className, "copy-feedback error");
  });
});

test("keeps due date copy buttons independent across loans", async () => {
  await withFakeTimers(async ({ scheduled, flush }) => {
    const loanA = makeDueDateRow("2026-12-27");
    const loanB = makeDueDateRow("2027-01-04");

    await copyLoanDueDate(loanA.button, { async writeText() {} });
    await copyLoanDueDate(loanB.button, {
      async writeText() {
        throw new Error("denied");
      },
    });

    assert.equal(loanA.button.textContent, "Copied");
    assert.equal(loanA.feedback.textContent, "Copied 2026-12-27");
    assert.equal(loanB.button.textContent, "Copy Due Date");
    assert.match(loanB.feedback.textContent, /Copy failed/);

    const [timerA] = scheduled.keys();
    flush(timerA);

    assert.equal(loanA.button.textContent, "Copy Due Date");
    assert.equal(loanA.feedback.hidden, true);
    assert.equal(loanB.feedback.hidden, false);
    assert.match(loanB.feedback.textContent, /Copy failed/);
  });
});
