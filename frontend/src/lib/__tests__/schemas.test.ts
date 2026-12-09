import { describe, expect, it } from "vitest";
import {
  collaborationSchema,
  otpRequestSchema,
  otpVerifySchema,
  registerSchema,
  whatsappTestSchema,
} from "../schemas";
import { formatINR } from "../utils";

describe("frontend validation & formatting", () => {
  it("validates registration passwords with letters and numbers", () => {
    expect(
      registerSchema.safeParse({
        name: "Priya Sharma",
        email: "priya@gmail.com",
        password: "Creator@2026",
      }).success
    ).toBe(true);

    expect(
      registerSchema.safeParse({
        name: "Priya Sharma",
        email: "priya@gmail.com",
        password: "onlyletters",
      }).success
    ).toBe(false);
  });

  it("validates OTP request, 6-digit OTP code, and WhatsApp test payloads", () => {
    expect(
      otpRequestSchema.safeParse({
        email: "priya@gmail.com",
        channel: "EMAIL",
      }).success
    ).toBe(true);

    expect(otpVerifySchema.safeParse({ otp: "123456" }).success).toBe(true);
    expect(otpVerifySchema.safeParse({ otp: "12ab56" }).success).toBe(false);

    expect(
      whatsappTestSchema.safeParse({
        to_phone: "+919876543210",
        message: "Test reminder",
      }).success
    ).toBe(true);
  });

  it("validates collaboration payload rules", () => {
    const valid = collaborationSchema.safeParse({
      brand_name: "Boat",
      agency_name: "Chtrbox",
      contact_person: "Rahul Sharma",
      contact_email: "rahul@gmail.com",
      contact_phone: "+919999999999",
      amount: "50000",
      due_date: "2027-01-31",
    });
    expect(valid.success).toBe(true);

    const invalidAmount = collaborationSchema.safeParse({
      brand_name: "Boat",
      contact_person: "Rahul Sharma",
      amount: 0,
      due_date: "2027-01-31",
    });
    expect(invalidAmount.success).toBe(false);
  });

  it("formats INR values cleanly", () => {
    expect(formatINR(50000)).toContain("50,000");
  });
});
