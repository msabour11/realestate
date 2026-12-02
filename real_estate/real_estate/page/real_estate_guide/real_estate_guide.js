frappe.pages["real-estate-guide"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Real Estate User Guide"),
		single_column: true,
	});
	// plain HTML: render_template would parse the CSS braces as template tags
	page.main.html(frappe.templates["real_estate_guide"]);
	const $root = page.main.find(".reg-guide");

	const set_lang = (lang) => {
		$root.find(".reg-lang").hide();
		$root.find(`.reg-lang[data-lang="${lang}"]`).show();
		page.set_secondary_action(lang === "ar" ? "English" : "العربية", () =>
			set_lang(lang === "ar" ? "en" : "ar")
		);
		try {
			localStorage.setItem("real_estate_guide_lang", lang);
		} catch (e) {}
	};
	let saved = null;
	try {
		saved = localStorage.getItem("real_estate_guide_lang");
	} catch (e) {}
	set_lang(saved || ((frappe.boot.lang || "en").startsWith("ar") ? "ar" : "en"));

	// in-page links: scroll instead of touching the desk route
	$root.on("click", "[data-goto]", function (e) {
		e.preventDefault();
		const target = $root.find(`.reg-lang:visible [data-section="${$(this).attr("data-goto")}"]`)[0];
		if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
	});
	// links to desk lists / forms
	$root.on("click", "[data-route]", function (e) {
		e.preventDefault();
		frappe.set_route($(this).attr("data-route").split("/"));
	});
};
