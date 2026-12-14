# 데이터 논문의 OA 상태 분포 시각화
#
# 입력: Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx ('AllDOIs' 또는 '최종통합' 시트)
#       oa_status_cache.json (lookup_oa_status.py 결과: OpenAlex → Unpaywall 폴백)
# 출력: figures/oa_*.png, figures/oa_*.csv
#
# 실행: Rscript scripts/plot_oa_distribution.R  (프로젝트 루트에서)

pkgs <- c("readxl", "dplyr", "tidyr", "ggplot2", "forcats", "scales", "jsonlite")
missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
suppressPackageStartupMessages({
  library(readxl); library(dplyr); library(tidyr)
  library(ggplot2); library(forcats); library(scales); library(jsonlite)
})

xlsx <- "Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx"
oa_json <- "oa_status_cache.json"
out_dir <- "figures"
dir.create(out_dir, showWarnings = FALSE)

year_from <- 2000
last_year <- 2026          # 수집 시점(2026-09) 기준 부분 연도
top_pubs <- 11
top_journals <- 15

# OA 유형 순서: 저널 차원의 OA → 논문 단위 OA → 비OA
oa_levels <- c("diamond", "gold", "hybrid", "bronze", "green", "closed", "unknown")
oa_labels <- c(diamond = "Diamond", gold = "Gold", hybrid = "Hybrid", bronze = "Bronze",
               green = "Green", closed = "Closed (non-OA)", unknown = "Unknown")
oa_colors <- c("Diamond" = "#4FB3D9", "Gold" = "#E8B517", "Hybrid" = "#8E5CC2",
               "Bronze" = "#B5702E", "Green" = "#3A9A5B", "Closed (non-OA)" = "#7F7F7F",
               "Unknown" = "#D0D0D0")

# 출판사 유형 (출판사-통제 기준). 엑셀의 '출판사유형' 열 대신 사용 — OUP를 Institutional로 분류
pub_type_map <- c(
  "Elsevier" = "Commercial Publisher", "Springer Nature" = "Commercial Publisher",
  "Wiley" = "Commercial Publisher", "Brill" = "Commercial Publisher",
  "OUP" = "Institutional Publisher", "Caltech Library" = "Institutional Publisher",
  "Museu de Ciències Naturals de Barcelona" = "Institutional Publisher",
  "Univ. of Natural Resources and Life Sciences Vienna" = "Institutional Publisher",
  "Wageningen University & Research Library" = "Institutional Publisher",
  "Pensoft" = "OA Publisher", "F1000Research" = "OA Publisher", "Copernicus" = "OA Publisher",
  "MDPI" = "OA Publisher", "Ubiquity Press" = "OA Publisher", "Frontiers" = "OA Publisher",
  "JMIR Publications" = "OA Publisher",
  "IUCr" = "Society Publisher", "GeoAI Data Society" = "Society Publisher",
  "AIP" = "Society Publisher"
)

short_names <- c(
  "Acta Crystallographica E: Structure Reports Online" = "Acta Crystallographica E",
  "Database: The Journal of Biological Databases and Curation" = "Database (OUP)",
  "Atomic Data and Nuclear Data Tables" = "Atomic Data & Nuclear Data Tables"
)

# ---- 글꼴 (Windows: Calibri) ----
font_family <- ""
if (.Platform$OS.type == "windows") {
  windowsFonts(calibri = windowsFont("Calibri"))
  font_family <- "calibri"
}
theme_set(theme_minimal(base_size = 11, base_family = font_family) +
            theme(plot.title = element_text(face = "bold"),
                  plot.title.position = "plot",
                  panel.grid.minor = element_blank(),
                  strip.text = element_text(face = "bold"),
                  legend.position = "bottom"))
caption_txt <- sprintf("Source: %s; OA status from OpenAlex (Unpaywall fallback)", xlsx)

save_plot <- function(p, name, width, height) {
  ggsave(file.path(out_dir, name), p, width = width, height = height,
         dpi = 300, bg = "white")
  message("saved: ", name)
}

# ---- 데이터 읽기 ----
sheets <- excel_sheets(xlsx)
sheet <- if ("AllDOIs" %in% sheets) "AllDOIs" else "최종통합"
message("reading sheet: ", sheet)
raw <- read_excel(xlsx, sheet = sheet, col_types = "text")

cache <- fromJSON(oa_json, simplifyVector = FALSE)
oa <- tibble(doi_key   = tolower(names(cache)),
             oa_status = vapply(cache, function(x) x$oa_status %||% NA_character_, ""),
             is_oa     = vapply(cache, function(x) isTRUE(x$is_oa), logical(1)),
             source    = vapply(cache, function(x) x$source %||% NA_character_, "")) |>
  distinct(doi_key, .keep_all = TRUE)

dp <- raw |>
  transmute(publisher = `출판사-통제`,
            pub_type  = unname(pub_type_map[`출판사-통제`]),
            journal   = `저널명`,
            doi       = DOI,
            year      = as.integer(`출판연도`)) |>
  filter(!is.na(year)) |>
  distinct(doi, .keep_all = TRUE) |>
  mutate(doi_key = tolower(doi)) |>
  left_join(oa, by = "doi_key") |>
  mutate(oa_status = if_else(is.na(oa_status) | !oa_status %in% oa_levels, "unknown", oa_status),
         oa = factor(oa_labels[oa_status], levels = oa_labels))
message(sprintf("DOIs: %s, matched in OA cache: %s", comma(nrow(dp)), comma(sum(!is.na(dp$source)))))

# 그룹별 OA 구성비 (100% 누적 막대용)
oa_mix <- function(df, ...) {
  df |>
    count(..., oa, name = "n") |>
    group_by(...) |>
    mutate(group_n = sum(n), share = n / group_n,
           oa_share = sum(n[oa != "Closed (non-OA)" & oa != "Unknown"]) / group_n) |>
    ungroup()
}
share_label <- function(s) ifelse(s >= 0.06, percent(s, accuracy = 1), "")

# ---- 1. 전체 OA 상태 분포 ----
overall <- dp |> count(oa) |> mutate(share = n / sum(n))
write.csv(overall, file.path(out_dir, "oa_overall.csv"), row.names = FALSE, fileEncoding = "UTF-8")
print(overall)
oa_rate <- sum(overall$n[!overall$oa %in% c("Closed (non-OA)", "Unknown")]) / sum(overall$n)

p1 <- ggplot(overall, aes(x = fct_rev(oa), y = n, fill = oa)) +
  geom_col(width = 0.7) +
  geom_text(aes(label = sprintf("%s (%.1f%%)", comma(n), share * 100)),
            hjust = -0.08, size = 3.6, family = font_family) +
  coord_flip() +
  scale_y_continuous(labels = comma, expand = expansion(mult = c(0, 0.2))) +
  scale_fill_manual(values = oa_colors, guide = "none") +
  labs(title = "OA status of data papers",
       subtitle = sprintf("All %s data papers; %.1f%% are open access (diamond, gold, hybrid, bronze or green)",
                          comma(nrow(dp)), oa_rate * 100),
       x = NULL, y = "Data papers", caption = caption_txt)
save_plot(p1, "oa_01_overall.png", 9, 5)

# ---- 2. 출판사별 OA 구성 ----
top_pub_names <- dp |> count(publisher, sort = TRUE) |> slice_head(n = top_pubs) |> pull(publisher)
pub_mix <- dp |> filter(publisher %in% top_pub_names) |> oa_mix(publisher)
write.csv(pub_mix, file.path(out_dir, "oa_by_publisher.csv"), row.names = FALSE, fileEncoding = "UTF-8")

stacked_bar <- function(d, group, title, subtitle) {
  d <- d |> mutate(grp = fct_reorder(sprintf("%s (n=%s)", {{ group }}, comma(group_n)), group_n))
  ggplot(d, aes(x = share, y = grp, fill = oa)) +
    # show.legend = TRUE: 데이터에 없는 OA 유형도 범례 색상 표시
    geom_col(width = 0.75, position = position_stack(reverse = TRUE), show.legend = TRUE) +
    geom_text(aes(label = share_label(share)), position = position_stack(vjust = 0.5, reverse = TRUE),
              size = 3, colour = "white", family = font_family) +
    scale_x_continuous(labels = percent, expand = c(0, 0)) +
    scale_fill_manual(values = oa_colors, name = NULL, drop = FALSE) +
    labs(title = title, subtitle = subtitle, x = "Share of data papers", y = NULL,
         caption = caption_txt) +
    guides(fill = guide_legend(nrow = 1)) +
    theme(panel.grid.major.y = element_blank(),
          plot.margin = margin(5.5, 18, 5.5, 5.5))   # x축 "100%" 라벨 잘림 방지
}
p2 <- stacked_bar(pub_mix, publisher,
                  sprintf("OA status of data papers by publisher (top %d)", top_pubs),
                  "Sorted by number of data papers; labels shown for shares of 6% or more")
save_plot(p2, "oa_02_by_publisher.png", 11, 6.5)

# ---- 3. 상위 저널별 OA 구성 ----
top_j <- dp |> count(journal, sort = TRUE) |> slice_head(n = top_journals) |> pull(journal)
journal_mix <- dp |>
  filter(journal %in% top_j) |>
  mutate(journal = recode(journal, !!!short_names)) |>
  oa_mix(journal)
write.csv(journal_mix, file.path(out_dir, "oa_by_journal_top15.csv"), row.names = FALSE, fileEncoding = "UTF-8")
p3 <- stacked_bar(journal_mix, journal,
                  sprintf("OA status of data papers in the top %d journals", top_journals),
                  "Sorted by number of data papers; labels shown for shares of 6% or more")
save_plot(p3, "oa_03_by_journal_top15.png", 11, 7.5)

# ---- 4. 연도별 OA 구성 추이 ----
year_mix <- dp |> filter(year >= year_from, year <= last_year) |> oa_mix(year)
write.csv(year_mix, file.path(out_dir, "oa_by_year.csv"), row.names = FALSE, fileEncoding = "UTF-8")

p4a <- ggplot(year_mix, aes(year, n, fill = oa)) +
  geom_col(width = 0.85, position = position_stack(reverse = TRUE)) +
  scale_fill_manual(values = oa_colors, name = NULL, drop = FALSE) +
  scale_y_continuous(labels = comma) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2)) +
  labs(title = "Data papers per year by OA status",
       subtitle = sprintf("%d–%d; %d is a partial year", year_from, last_year, last_year),
       x = NULL, y = "Data papers", caption = caption_txt) +
  guides(fill = guide_legend(nrow = 1)) +
  theme(panel.grid.major.x = element_blank())
save_plot(p4a, "oa_04_yearly_counts.png", 11, 6)

year_rate <- year_mix |> distinct(year, group_n, oa_share)
p4b <- ggplot(year_mix, aes(year, share, fill = oa)) +
  geom_col(width = 0.9, position = position_stack(reverse = TRUE)) +
  geom_text(data = year_rate, aes(x = year, y = 1.02, label = comma(group_n)),
            inherit.aes = FALSE, size = 2.6, angle = 90, hjust = 0, colour = "grey35",
            family = font_family) +
  scale_fill_manual(values = oa_colors, name = NULL, drop = FALSE) +
  scale_y_continuous(labels = percent, breaks = seq(0, 1, 0.25),
                     limits = c(0, 1.12), expand = c(0, 0)) +
  scale_x_continuous(breaks = seq(year_from, last_year, 2)) +
  labs(title = "OA composition of data papers by year",
       subtitle = "Share of each OA status per publication year; number above bar = data papers that year",
       x = NULL, y = "Share of data papers", caption = caption_txt) +
  guides(fill = guide_legend(nrow = 1)) +
  theme(panel.grid.major.x = element_blank())
save_plot(p4b, "oa_05_yearly_share.png", 11, 6)

# ---- 5. 출판사 유형별 OA 구성 ----
unmapped <- setdiff(unique(dp$publisher), names(pub_type_map))
if (length(unmapped)) warning("publisher type not mapped: ", paste(unmapped, collapse = ", "))
type_size <- dp |>
  filter(!is.na(pub_type)) |>
  group_by(pub_type) |>
  summarise(publishers = n_distinct(publisher), journals = n_distinct(journal), .groups = "drop")
print(type_size)
type_mix <- dp |>
  filter(!is.na(pub_type)) |>
  oa_mix(pub_type) |>
  left_join(type_size, by = "pub_type") |>
  mutate(type_label = sprintf("%s\n%d publishers · %d journals", pub_type, publishers, journals))
write.csv(type_mix, file.path(out_dir, "oa_by_publisher_type.csv"), row.names = FALSE, fileEncoding = "UTF-8")
p5 <- stacked_bar(type_mix, type_label, "OA share by publisher type",
                  "Share of data papers by OA status; labels shown for shares of 6% or more") +
  theme(axis.text.y = element_text(lineheight = 1.1))
save_plot(p5, "oa_06_by_publisher_type.png", 11, 5)

message("done: ", normalizePath(out_dir))
