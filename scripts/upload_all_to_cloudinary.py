import os
import json
import zipfile
import cloudinary
import cloudinary.uploader

# Cloudinary credentials
cloudinary.config(
    cloud_name="zbwbepal",
    api_key="287933563881611",
    api_secret="-ECeTGzcsNtjkAvSCOmjZMyxpD8",
    secure=True,
)

ZIP_PATH = "data/course_videos/Course.zip"
COURSES_JSON = "data/courses.json"
TEMP_DIR = "temp_upload"

# Known already uploaded
ALREADY_UPLOADED = {
    1: "https://res.cloudinary.com/zbwbepal/video/upload/v1791625267/yanashri_lessons/ks8cstdrqzvjkhztbqmi.mp4",
    8: "https://res.cloudinary.com/zbwbepal/video/upload/v1791624772/yanashri_lessons/sjrdj49nmag1okmx976m.mov",
}

CHAPTER_ENTRIES = {
    2: "MPv/MPv Lesson1/2R.mp4",
    3: "MPv/MPv Lesson1/3G.mp4",
    4: "MPv/MPv Lesson1/4M.mp4",
    5: "MPv/MPv Lesson1/5P.mp4",
    6: "MPv/MPv Lesson1/6D.mp4",
    7: "MPv/MPv Lesson1/7N.mp4",
    9: "MPv/MPv Lesson2 Sarali Varisai/1.mp4",
}

def main():
    os.makedirs(TEMP_DIR, exist_ok=True)
    zf = zipfile.ZipFile(ZIP_PATH, "r")

    with open(COURSES_JSON, "r", encoding="utf-8") as f:
        courses_data = json.load(f)

    uploaded_map = dict(ALREADY_UPLOADED)

    for ch_id, entry in CHAPTER_ENTRIES.items():
        if ch_id in uploaded_map:
            print(f"[skip] Chapter {ch_id} already uploaded")
            continue

        print(f"[uploading] Chapter {ch_id} ({entry})...")
        extracted_path = zf.extract(entry, TEMP_DIR)
        size_mb = os.path.getsize(extracted_path) / (1024 * 1024)
        print(f"  Extracted: {extracted_path} ({size_mb:.2f} MB)")

        try:
            res = cloudinary.uploader.upload_large(
                extracted_path,
                resource_type="video",
                folder="yanashri_lessons",
            )
            url = res.get("secure_url")
            print(f"  Success: {url}")
            uploaded_map[ch_id] = url
        except Exception as e:
            print(f"  Error uploading {entry}: {e}")
        finally:
            if os.path.exists(extracted_path):
                os.remove(extracted_path)

    # Update courses.json
    for chapter in courses_data.get("chapters", []):
        cid = chapter.get("id")
        if cid in uploaded_map:
            chapter["video_external_url"] = uploaded_map[cid]
            chapter["video_url"] = uploaded_map[cid]
            print(f"[linked] Chapter {cid} -> {uploaded_map[cid]}")

    with open(COURSES_JSON, "w", encoding="utf-8") as f:
        json.dump(courses_data, f, indent=2)

    print("\nAll chapters successfully linked with Cloudinary CDN URLs in data/courses.json!")

if __name__ == "__main__":
    main()
