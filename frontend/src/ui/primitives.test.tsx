/** The design-system primitives (specs/NUTRI-18.md AC-2, AC-4, AC-5).
 *
 * Roles, names and aria-pressed are what the screen and E2E tests select on, so they are
 * asserted here once. AC-4 asks that "selected" never rely on colour alone: every selectable
 * primitive renders a shape (a check, a filled circle, a thumb) that is present only when
 * selected, and these tests pin that marker. */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  Button,
  Card,
  Checkbox,
  Chip,
  ConfidenceBadge,
  EmptyState,
  Field,
  IconButton,
  ListGroup,
  ListRow,
  Loading,
  Notice,
  PdfPreview,
  Screen,
  Section,
  SegmentedControl,
  ToggleRow,
} from ".";

describe("Button", () => {
  test("is a type=button with its variant and size", () => {
    render(
      <Button variant="tinted" size="large">
        Upload
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Upload" });
    expect(button).toHaveAttribute("type", "button");
    expect(button).toHaveClass("btn", "btn-tinted", "btn-large");
  });

  test("defaults to a filled, regular button and passes props through", async () => {
    const onClick = vi.fn();
    render(
      <Button type="submit" disabled={false} onClick={onClick}>
        Log in
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Log in" });
    expect(button).toHaveAttribute("type", "submit");
    expect(button).toHaveClass("btn", "btn-filled");
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe("Screen", () => {
  test("renders one level-1 heading, the back button and the bottom actions", async () => {
    const onBack = vi.fn();
    render(
      <Screen title="Meal history" back={{ label: "Back", onClick: onBack }} actions={<Button>Save</Button>}>
        <p>content</p>
      </Screen>,
    );
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Meal history" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(onBack).toHaveBeenCalledOnce();
    expect(screen.getByRole("main")).toContainElement(screen.getByText("content"));
    expect(screen.getByRole("button", { name: "Save" })).toBeInTheDocument();
  });

  test("the compact nav-bar title is hidden from assistive tech (the h1 is the name)", () => {
    const { container } = render(<Screen title="Nutrition">x</Screen>);
    const compact = container.querySelector("[data-compact-title]");
    expect(compact).toHaveTextContent("Nutrition");
    expect(compact).toHaveAttribute("aria-hidden", "true");
  });

  test("a trailing nav-bar action is rendered as given", () => {
    render(<Screen title="Home" trailing={<Button variant="plain">Log out</Button>}>x</Screen>);
    expect(screen.getByRole("button", { name: "Log out" })).toBeInTheDocument();
  });
});

describe("SegmentedControl", () => {
  const OPTIONS = [
    { value: "day", label: "Today" },
    { value: "week", label: "This week" },
  ];

  test("buttons mode: a labelled group of aria-pressed buttons", async () => {
    const onChange = vi.fn();
    render(<SegmentedControl label="Period" options={OPTIONS} value="day" onChange={onChange} />);
    const group = screen.getByRole("group", { name: "Period" });
    expect(within(group).getByRole("button", { name: "Today" })).toHaveAttribute("aria-pressed", "true");
    expect(within(group).getByRole("button", { name: "This week" })).toHaveAttribute("aria-pressed", "false");
    await userEvent.click(screen.getByRole("button", { name: "This week" }));
    expect(onChange).toHaveBeenCalledWith("week");
  });

  test("AC-4: the sliding thumb marks the selected segment, not colour alone", () => {
    const { container } = render(
      <SegmentedControl label="Period" options={OPTIONS} value="week" onChange={() => {}} />,
    );
    const thumb = container.querySelector("[data-thumb]") as HTMLElement;
    expect(thumb).toHaveAttribute("aria-hidden", "true");
    expect(thumb.style.getPropertyValue("--index")).toBe("1");
    expect(thumb.style.getPropertyValue("--count")).toBe("2");
  });

  test("radio mode: a radiogroup of named radios", async () => {
    const onChange = vi.fn();
    render(
      <SegmentedControl
        mode="radio"
        name="portion"
        label="Portion size"
        options={[
          { value: "small", label: "Small" },
          { value: "medium", label: "Medium" },
        ]}
        value="medium"
        onChange={onChange}
      />,
    );
    const group = screen.getByRole("radiogroup", { name: "Portion size" });
    expect(within(group).getByRole("radio", { name: "Medium" })).toBeChecked();
    await userEvent.click(within(group).getByRole("radio", { name: "Small" }));
    expect(onChange).toHaveBeenCalledWith("small");
  });
});

describe("Chip", () => {
  test("AC-4: a toggle chip shows a check only while pressed", () => {
    const { rerender } = render(
      <Chip selected={false} onClick={() => {}}>
        Vegetarian
      </Chip>,
    );
    const chip = screen.getByRole("button", { name: "Vegetarian" });
    expect(chip).toHaveAttribute("aria-pressed", "false");
    expect(chip.querySelector('[data-icon="check"]')).toBeNull();
    rerender(
      <Chip selected onClick={() => {}}>
        Vegetarian
      </Chip>,
    );
    expect(chip).toHaveAttribute("aria-pressed", "true");
    expect(chip.querySelector('[data-icon="check"]')).not.toBeNull();
  });

  test("an action chip has no pressed state", () => {
    render(<Chip onClick={() => {}}>quinoa</Chip>);
    const chip = screen.getByRole("button", { name: "quinoa" });
    expect(chip).not.toHaveAttribute("aria-pressed");
    expect(chip).toHaveClass("chip");
  });
});

describe("ToggleRow", () => {
  test("AC-4: done shows a filled check, not done an empty circle", async () => {
    const onToggle = vi.fn();
    const { rerender } = render(
      <ToggleRow pressed={false} title="Breakfast · 7:30" detail="oats 60 g" onToggle={onToggle} />,
    );
    const row = screen.getByRole("button", { name: /breakfast/i });
    expect(row).toHaveAttribute("aria-pressed", "false");
    expect(row.querySelector('[data-icon="circle"]')).not.toBeNull();
    await userEvent.click(row);
    expect(onToggle).toHaveBeenCalledOnce();
    rerender(<ToggleRow pressed title="Breakfast · 7:30" detail="oats 60 g" onToggle={onToggle} />);
    expect(row).toHaveAttribute("aria-pressed", "true");
    expect(row.querySelector('[data-icon="check-circle"]')).not.toBeNull();
    expect(row).toHaveTextContent("oats 60 g");
  });
});

describe("ConfidenceBadge", () => {
  test.each([
    ["high", 0.93, "High · 93%"],
    ["medium", 0.7, "Medium · 70%"],
    ["low", 0.41, "Low · 41%"],
  ] as const)("NFR-05: %s confidence reads as text with a band shape", (band, confidence, text) => {
    render(<ConfidenceBadge band={band} confidence={confidence} />);
    const badge = screen.getByText(text).closest("span.badge") as HTMLElement;
    expect(badge).toHaveAttribute("data-band", band);
    expect(badge.querySelector("svg")).not.toBeNull();
  });

  test("a user-added row says so", () => {
    render(<ConfidenceBadge band="user" />);
    expect(screen.getByText("Added by you")).toBeInTheDocument();
  });
});

describe("Notice", () => {
  test("errors are alerts with an icon", () => {
    render(<Notice tone="error">We couldn't load your summary just now.</Notice>);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("We couldn't load your summary just now.");
    expect(alert.querySelector("svg")).not.toBeNull();
  });

  test("warnings are alerts too; info is not", () => {
    render(
      <>
        <Notice tone="warning">2 items unreadable</Notice>
        <Notice tone="info">No plan yet</Notice>
      </>,
    );
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent("2 items unreadable");
  });
});

describe("Field", () => {
  test("labels its input", async () => {
    render(<Field label="Email" type="email" defaultValue="" />);
    const input = screen.getByLabelText("Email");
    expect(input).toHaveAttribute("type", "email");
    await userEvent.type(input, "a@b.co");
    expect(input).toHaveValue("a@b.co");
  });
});

describe("ListGroup and ListRow", () => {
  test("a navigation row is a button named by its title, with detail text", async () => {
    const onClick = vi.fn();
    render(
      <ListGroup header="Today">
        <ListRow title="Today's checklist" detail="2 of 4 done" onClick={onClick} />
        <ListRow title="Static row" trailing="255 kcal" />
      </ListGroup>,
    );
    expect(screen.getByText("Today")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: /today's checklist/i }));
    expect(onClick).toHaveBeenCalledOnce();
    expect(screen.getByText("255 kcal")).toBeInTheDocument();
  });
});

describe("Checkbox", () => {
  test("AC-4: a real checkbox whose mark changes shape when checked", async () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <Checkbox checked={false} onChange={onChange}>
        white rice
      </Checkbox>,
    );
    const box = screen.getByRole("checkbox", { name: "white rice" });
    expect(box).not.toBeChecked();
    const label = box.closest("label") as HTMLElement;
    expect(label.querySelector('[data-icon="circle"]')).not.toBeNull();
    await userEvent.click(screen.getByText("white rice"));
    expect(onChange).toHaveBeenCalledOnce();
    rerender(
      <Checkbox checked onChange={onChange}>
        white rice
      </Checkbox>,
    );
    expect(box).toBeChecked();
    expect(label.querySelector('[data-icon="check-circle"]')).not.toBeNull();
  });
});

describe("Notice announce", () => {
  test("a warning can be shown without interrupting (announce={false})", () => {
    render(
      <Notice tone="warning" announce={false}>
        Low confidence – tap to include
      </Notice>,
    );
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText("Low confidence – tap to include")).toBeInTheDocument();
  });
});

describe("Card, EmptyState and Loading", () => {
  test("a muted card is marked for styling", () => {
    const { container } = render(
      <Card as="li" muted>
        excluded
      </Card>,
    );
    expect(container.querySelector("li.card")).toHaveAttribute("data-muted");
  });

  test("Card renders as the element asked for", () => {
    const { container } = render(<Card as="section">q</Card>);
    expect(container.querySelector("section.card")).toHaveTextContent("q");
  });

  test("EmptyState shows a title, a message and an optional action", () => {
    render(<EmptyState icon="list" title="No plan yet" message="Upload a plan." action={<Button>Upload</Button>} />);
    expect(screen.getByText("No plan yet")).toBeInTheDocument();
    expect(screen.getByText("Upload a plan.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload" })).toBeInTheDocument();
  });

  test("Loading is a polite live region with its message", () => {
    render(<Loading>Looking at your plate…</Loading>);
    expect(screen.getByText("Looking at your plate…").closest("[aria-live]")).toHaveAttribute(
      "aria-live",
      "polite",
    );
  });
});

describe("IconButton", () => {
  test("is named by its label, not its glyph, and is a full touch target", async () => {
    const onClick = vi.fn();
    render(<IconButton icon="minus-circle" label="Remove item oats" onClick={onClick} />);
    const button = screen.getByRole("button", { name: "Remove item oats" });
    expect(button).toHaveClass("icon-btn");
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe("Section", () => {
  test("is a region named by its heading", () => {
    render(
      <Section title="Restrictions">
        <p>no peanuts</p>
      </Section>,
    );
    const region = screen.getByRole("region", { name: "Restrictions" });
    expect(within(region).getByRole("heading", { name: "Restrictions" })).toBeInTheDocument();
  });
});

describe("PdfPreview", () => {
  test("embeds the document with a title", () => {
    render(<PdfPreview src="blob:plan" title="Your diet plan" />);
    expect(screen.getByTitle("Your diet plan")).toHaveAttribute("src", "blob:plan");
  });
});
