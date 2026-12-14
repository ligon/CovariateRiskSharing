;;; org-export-helpers.el --- Export helpers for risk-sharing-results.org
;;
;; Provides org-mode export functionality without requiring external packages.
;; This ensures the replication package is self-contained.

;;; Code:

(defun org-export-ignore-headlines (data backend info)
  "Remove headlines tagged with :ignore: but keep their contents.
This provides the same functionality as ox-extra's ignore-headlines
feature without requiring the org-contrib package."
  (org-element-map data 'headline
    (lambda (headline)
      (when (member "ignore" (org-element-property :tags headline))
        (let ((contents (org-element-contents headline)))
          (mapc (lambda (el) (org-element-insert-before el headline))
                contents))
        (org-element-extract-element headline))))
  data)

;; Register the filter
(add-hook 'org-export-filter-parse-tree-functions 'org-export-ignore-headlines)

(defun risk-sharing-current-notes (backend)
  "Label a release build and omit archived counts in the temporary export buffer."
  (when (and (eq backend 'latex) (equal (getenv "LIBS") "current"))
    (goto-char (point-min))
    (search-forward "* Introduction\n")
    (insert "\nThis replication uses "
            (with-temp-buffer
              (insert-file-contents "../requirements-current.txt")
              (re-search-forward "^lsms_library==\\(.+\\)$")
              (let ((lsms (match-string 1)))
                (re-search-forward "^CFEDemands==\\(.+\\)$")
                (format "LSMS Library %s and CFEDemands %s" lsms (match-string 1))))
            " with the "
            (or (getenv "W_ESTIMATOR") "default")
            " welfare estimator.\n")
    ;; graph_beta passes xerr=se. Both monthly plots pass yerr=1.96*se.
    (search-forward "#+name: fig:beta_estimates")
    (search-forward "Horizontal bars are 95% confidence intervals.")
    (replace-match "Horizontal bars extend one bootstrap standard error in each direction." t t)
    (while (search-forward "Error bars cover a span of two standard errors about the point estimate." nil t)
      (replace-match "Error bars extend 1.96 standard errors in each direction." t t))
    ;; Fit the eight waves and pooled column within the report margins.
    (search-forward "#+name: tab:shocks_by_year")
    (search-forward "#+attr_latex: :booktabs t")
    (insert " :font \\footnotesize")
    ;; Repeat the tile credits at a legible size in the print edition.
    (dolist (shock '("drought" "flood" "pests"))
      (search-forward (concat "#+name: fig:" shock "_reports"))
      (search-forward "#+caption:")
      (end-of-line)
      (insert " Basemap \\copyright{} OpenStreetMap contributors, \\copyright{} CARTO."))
    (goto-char (point-min))
    ;; The demand sample and the estimation samples are different.
    (while (search-forward "$H$," nil t)
      (replace-match "" t t))
    (goto-char (point-min))
    (search-forward "\\label{tab:between_variance}")
    (flush-lines "^\\\\item\\[\\$[NHT]\\$\\]" (point) (point-max))
    (goto-char (point-min))
    (flush-lines "^\\\\item\\[\\(\\$H\\$\\|I\\)\\]" (point) (point-max))
    (while (re-search-forward "^\\\\item\\[\\$N\\$\\].*$" nil t)
      (replace-match "\\item[$N$]{The household characteristics table reports the demand sample. Regression samples vary with data availability and exclude singletons.}"
                     t t))))

(add-hook 'org-export-before-processing-hook 'risk-sharing-current-notes)

(provide 'org-export-helpers)
;;; org-export-helpers.el ends here
