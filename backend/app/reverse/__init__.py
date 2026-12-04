"""Video analyzer (admin only): reverse engineer a reference video into a Shotstack template.

  analyze.py   measures the video with OpenCV (cuts, fades through black, pop-ins, zoom, the title that stays on screen,
               black bars, QR end cards) and draws contact sheets. No AI, no cost.
  design.py    Claude (vision) reads the sheets + measurements and writes the template JSON, which our validator checks.
  service.py   the job: started by Supabase (video_analyses row -> trigger -> pg_net -> /internal/analyses/{id}/run).
"""
