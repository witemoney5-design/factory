"""Growth and distribution (T-054), manual publishing mode: FACTORY packages finished videos for the owner's Content
Inbox and never uploads anything. See pipelines/CONTRACT.md, "Manual publishing mode".

    packaging    titles, descriptions, hashtags, pinned comment, metadata, posting time, checks -> grw_packages
    thumbnails   candidate frames, safe-zone text layout, mobile readability check (ffmpeg, stdlib)
    feed         inbox-ready items, reserve vs cadence_videos_per_day, published state
    requests     consumer of ops_requests (regenerate package / thumbnail; revision hand-off)
    performance  owner-entered stats (+ read-only YouTube Analytics when connected) -> grw_performance
    status       status() for the dashboard
CLI: python3 -m pipelines.growth --help
"""
