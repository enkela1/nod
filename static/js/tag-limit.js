document.querySelectorAll("[data-max-choices]").forEach((group) => {
    const maxChoices = Number(group.dataset.maxChoices);
    const checkboxes = group.querySelectorAll('input[type="checkbox"]');

    function updateCheckboxes() {
        const checkedCount = group.querySelectorAll('input[type="checkbox"]:checked').length;
        checkboxes.forEach((checkbox) => {
            checkbox.disabled = !checkbox.checked && checkedCount >= maxChoices;
        });
    }

    group.addEventListener("change", updateCheckboxes);
    updateCheckboxes();
});
