"""
simulate - Sinh dữ liệu cho từng nhóm kịch bản (một file một nhóm).

Mỗi module nhóm có cùng giao diện:
    GROUP                                   tên nhóm, trùng thư mục data/<nhóm>/ và results/<nhóm>/
    SCENARIOS                               kịch bản -> tham số
    generate(scenario, n, seed) -> df       một rep; seed là int hoặc np.random.SeedSequence
    truth(scenario) -> float                ATE tổng thể (đích của bias/coverage)
    analyses(scenario) -> dict              các cách phân tích (tập biến / mã hóa) của kịch bản
    design(df, scenario, analysis)          ma trận thiết kế CÓ cột chặn, dùng cho OLS, PS và outcome
    covariates(df, scenario, analysis)      DataFrame các cột để kiểm tra balance

    (variable thêm omitted() và cell_counts(); role thêm các hàm DAG)

Ghi/đọc data/ dùng base.write(sim, scenario, n, R) và base.load(sim, scenario, n).
"""
