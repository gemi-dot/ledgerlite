const peso = new Intl.NumberFormat("en-PH", {
  style: "currency",
  currency: "PHP",
  minimumFractionDigits: 2,
});

export function money(value: string | number): string {
  return peso.format(Number(value));
}

const dateTime = new Intl.DateTimeFormat("en-PH", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function when(iso: string | null): string {
  return iso ? dateTime.format(new Date(iso)) : "—";
}
