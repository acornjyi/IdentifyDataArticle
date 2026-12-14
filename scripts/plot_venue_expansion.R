# 데이터 논문 게재 저널(venue) 기반의 확장 추이
#
# 입력: Extnd_List of data journals_20280902.xlsx ('Merged' 시트: 저널 목록 + Title variants)
#       Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx ('AllDOIs' 또는 '최종통합' 시트)
# 출력: figures/venue_expansion.png, figures/venue_expansion.csv
#
# 연도별로 (1) 데이터 논문을 1편 이상 낸 저널 수, (2) 첫 데이터 논문을 낸 저널 수를 센다.
# 저널 목록에 있는 저널만 대상으로 한다 (제목·이형 제목을 정규화해 매칭).
#
# 실행: Rscript scripts/plot_venue_expansion.R  (프로젝트 루트에서)

pkgs <- c("readxl", "dplyr", "tidyr", "ggplot2", "scales")
missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, repos = "https://cloud.r-project.org")
suppressPackageStartupMessages({
  library(readxl); library(dplyr); library(tidyr); library(ggplot2); library(scales)
})

journal_list <- "Extnd_List of data journals_20280902.xlsx"
xlsx <- "Expnd_DataPaper_DOI_StandardType_20260902_v6.xlsx"
out_dir <- "figures"
dir.create(out_dir, showWarnings = FALSE)
last_year <- 2026          # 수집 시점 기준 부분 연도
list_only <- FALSE         # TRUE: 저널 목록에 있는 저널만, FALSE: DOI 데이터의 전체 저널

# ---- 글꼴 (Windows: Calibri) ----
font_family <- ""
if (.Platform$OS.type == "windows") {
  windowsFonts(calibri = windowsFont("Calibri"))
  font_family <- "calibri"
}
theme_set(theme_minimal(base_size = 11, base_family = font_family) +
            theme(plot.title = element_text(face = "bold", hjust = 0.5),
                  panel.grid.minor = element_blank(),
                  axis.line = element_line(colour = "grey20", linewidth = 0.4),
                  legend.position = "inside",
                  legend.position.inside = c(0.02, 0.98),
                  legend.justification = c(0, 1),
                  legend.background = element_blank(),
                  legend.box.background = element_rect(fill = "white", colour = "grey85"),
                  legend.text = element_text(size = 9),
                  legend.key.height = unit(10, "pt")))

# 제목 정규화: 소문자, & → and, 영숫자 외 제거
norm_title <- function(x) gsub("[^a-z0-9]", "", gsub("&", "and", tolower(x)))

# ---- 저널 목록 ----
jl <- read_excel(journal_list, sheet = "Merged", col_types = "text")
list_names <- c(jl$`Journal Title`, unlist(strsplit(na.omit(jl$`Title variants`), "|", fixed = TRUE)))
list_keys <- unique(norm_title(trimws(list_names[!is.na(list_names) & trimws(list_names) != ""])))

# ---- 데이터 논문 ----
sheets <- excel_sheets(xlsx)
sheet <- if ("AllDOIs" %in% sheets) "AllDOIs" else "최종통합"
dp <- read_excel(xlsx, sheet = sheet, col_types = "text") |>
  transmute(journal = `저널명`, doi = DOI, year = as.integer(`출판연도`)) |>
  filter(!is.na(year)) |>
  distinct(doi, .keep_all = TRUE) |>
  mutate(in_list = norm_title(journal) %in% list_keys)

unmatched <- dp |> filter(!in_list) |> distinct(journal) |> pull(journal)
message(sprintf("journals with DOIs: %d, in journal list: %d, not in list: %d",
                n_distinct(dp$journal), n_distinct(dp$journal[dp$in_list]), length(unmatched)))
if (length(unmatched)) message("not in list: ", paste(unmatched, collapse = "; "))
if (list_only) dp <- filter(dp, in_list)
n_listed <- n_distinct(dp$journal[dp$in_list])

# ---- 연도별 집계 ----
years <- seq(min(dp$year), last_year)
active <- dp |> distinct(journal, year) |> count(year, name = "active")
first <- dp |> group_by(journal) |> summarise(year = min(year), .groups = "drop") |>
  count(year, name = "first")
venue <- tibble(year = years) |>
  left_join(active, by = "year") |>
  left_join(first, by = "year") |>
  mutate(across(c(active, first), \(x) coalesce(x, 0L)),
         cumulative = cumsum(first))
write.csv(venue, file.path(out_dir, "venue_expansion.csv"), row.names = FALSE, fileEncoding = "UTF-8")

series <- c("Journals with ≥1 data article that year" = "#2C6E9B",
            "Journals issuing their first data article" = "#D9632B")
p <- ggplot(venue, aes(year)) +
  geom_col(aes(y = first, fill = names(series)[2]), width = 0.8) +
  geom_line(aes(y = active, colour = names(series)[1]), linewidth = 1) +
  scale_fill_manual(values = series, name = NULL) +
  scale_colour_manual(values = series, name = NULL) +
  scale_x_continuous(breaks = seq(1970, 2020, 10), expand = expansion(mult = 0.01)) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.05))) +
  labs(title = "Expansion of the venue base for data articles",
       x = "Publication year", y = "Number of journals",
       caption = sprintf("%d journals with ≥1 data article (%d in the data journal list); %d is a partial year",
                         n_distinct(dp$journal), n_listed, last_year)) +
  guides(colour = guide_legend(order = 1), fill = guide_legend(order = 2)) +
  theme(legend.spacing.y = unit(0, "pt"), legend.margin = margin(2, 6, 2, 6))
ggsave(file.path(out_dir, "venue_expansion.png"), p, width = 9, height = 3.6, dpi = 300, bg = "white")
message("saved: venue_expansion.png")
