/* Transaction filter & UX helpers */
document.addEventListener('DOMContentLoaded', function () {
    const form = document.getElementById('txFilterForm');
    if (!form) return;

    const autoFields = form.querySelectorAll('select[name="sort_by"], select[name="algorithm"]');
    autoFields.forEach(el => {
        el.addEventListener('change', () => form.submit());
    });
});
