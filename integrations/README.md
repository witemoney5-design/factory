# integrations/ (paused)

Manual publishing mode (owner decision, 2026-12-17; see `pipelines/CONTRACT.md`): **FACTORY never uploads**. The owner
publishes every video by hand from the Content Inbox.

Work on upload integrations (YouTube Data API `videos.insert`, TikTok Content Posting API) is paused. No upload code was
written, nothing here is imported by any pipeline, and nothing was ever executed against a platform. No accounts, OAuth
clients or tokens exist.

Facts gathered before the pause (for whoever resumes this; re-check before use):
- Verified, https://developers.google.com/youtube/v3/docs/videos/insert (page dated 2026-12-03): `videos.insert` uses a
  dedicated upload quota bucket, 1 unit per call, default 100 uploads per day per project; `status.privacyStatus`
  defaults to `public` when omitted.
- Verified, https://developers.google.com/youtube/v3/revision_history (entry of 2026-11-02): uploads from unverified API
  projects are no longer locked to private (reverses the 2020-07-28 rule).
- Verified, https://developers.google.com/youtube/v3/docs/videos: `status.containsSyntheticMedia` discloses realistic
  altered or synthetic content; title max 100 characters, description max 5,000, tags 500 in total, no `<` or `>`.
- Verified, https://developers.tiktok.com/doc/content-posting-api-get-started (dated 2026-12-16): until the app passes
  the Content Posting API audit, every direct post is private; drafts go to the creator's inbox
  (`/v2/post/publish/inbox/video/init/`, max 5 pending drafts per 24 h); `post_info.is_aigc` sets the AI-generated label.
- Verified, https://developers.tiktok.com/doc/content-sharing-guidelines (dated 2026-11-30): a tool that only uploads to
  accounts you or your team manage is listed as not acceptable for the Direct Post audit.
