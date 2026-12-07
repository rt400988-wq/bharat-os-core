# AIKosh KCC dataset provenance

- Dataset page: https://aikosh.indiaai.gov.in/home/datasets/details/kisan_call_centre_kcc_transcripts_of_farmers_queries_and_answers.html
- Public metadata PDF supplied for this task: https://drive.google.com/file/d/1U1UI_Rvl7EueV4PIzujLgBu-VDrQe7DW/view?usp=drivesdk
- SDK reference: https://pypi.org/project/aikosh/
- Official AIKosh user manual: https://aikosh.indiaai.gov.in/home/user-manual/
- Official toolkit: https://aikosh.indiaai.gov.in/home/toolkit

The official dataset page and supplied metadata document identify the dataset as `533a1a9c-0e1a-4242-b8ab-92fffb50ef13`, titled “Kisan Call Centre (KCC) - Transcripts of farmers queries and answers”, owned/uploaded through IndiaAI, with district-wise and month-wise farmer queries and Farm Tele Advisor answers. The listed license is Open Government License, India, with India as geographical coverage and agriculture/rural development as the sector.

The supplied metadata document’s access instructions show `pip install aikosh`, `import aikosh`, `aikosh.set_access_key("your-api-key")`, and `aikosh.download({"type": "dataset", "identifier": "533a1a9c-0e1a-4242-b8ab-92fffb50ef13", "destination_path": "./data/"})`. The current PyPI SDK documents the same download shape and `get_metadata("dataset", dataset_id)`; it also documents `set_api_key`, so the adapter supports both SDK method names while preferring the documented `set_access_key` call.

Raw downloads are written to `data/kcc/`, which is gitignored. The benchmark report records whether the slice came from AIKosh or the deterministic fallback, and always carries the dataset ID and license citation.
