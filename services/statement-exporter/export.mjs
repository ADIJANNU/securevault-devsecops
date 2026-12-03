import { S3Client, PutObjectCommand } from "@aws-sdk/client-s3";

const bucket = process.env.S3_BUCKET || "securevault-test";
const endpoint = process.env.AWS_ENDPOINT_URL || "http://localhost:4566";
const region = process.env.AWS_DEFAULT_REGION || "ap-south-1";

const s3 = new S3Client({
  region,
  endpoint,
  forcePathStyle: true,
  credentials: {
    accessKeyId: process.env.AWS_ACCESS_KEY_ID || "test",
    secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY || "test",
  },
});

const accountId = process.env.ACCOUNT_ID || "acc_alice";
const payload = {
  service: "statement-exporter",
  account_id: accountId,
  exported_at: new Date().toISOString(),
  note: "Sample wallet statement generated for Day 1 S3 test",
};

const key = `statements/${accountId}-${Date.now()}.json`;

await s3.send(
  new PutObjectCommand({
    Bucket: bucket,
    Key: key,
    Body: JSON.stringify(payload, null, 2),
    ContentType: "application/json",
  })
);

console.log(JSON.stringify({ uploaded: true, bucket, key }));
