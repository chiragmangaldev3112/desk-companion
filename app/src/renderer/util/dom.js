export const $ = (id) => document.getElementById(id);
export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** True if the event started on a part of the UI that takes clicks. */
export const onUi = (event) => Boolean(event.target.closest('.hit'));
