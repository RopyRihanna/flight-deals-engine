<?php
/**
 * Plugin Name: Flight Deals ACF REST
 * Description: Enables ACF fields via REST API for the Flight Deals Agent
 * Version: 1.0
 * Author: Flight Deals Agent
 */

// Prevent direct access
if (!defined('ABSPATH')) {
    exit;
}

/**
 * Register ACF fields for REST API
 */
add_action('rest_api_init', function () {
    // Register meta fields for 'okazje' CPT
    // Field names match actual WordPress ACF configuration
    $fields = array(
        'miasto_wylotu',
        'miasto_przylotu',
        'lotnisko_wylotu',
        'lotnisko_przylotu',
        'data_wylotu',
        'data_powrotu',
        'cena',
        'cena_regularna',
        'rabat',  // NOT procent_rabatu
        'waluta',
        'link_rezerwacji',  // NOT link_do_rezerwacji
        'linia_lotnicza',
        'typ_lotu',
        'klasa_podrozy',
        'bagaz_podreczny',
        'bagaz_rejestrowany',
        'wyroznienie',  // NOT wyrozniona_oferta
        'kontynent',
        'data_wygasniecia',  // NOT data_wygasniecia_oferty
        'pokaz_mape'
    );

    foreach ($fields as $field) {
        register_post_meta('okazje', $field, array(
            'show_in_rest' => true,
            'single' => true,
            'type' => 'string',
            'auth_callback' => function () {
                return current_user_can('edit_posts');
            }
        ));
    }
});

/**
 * Add 'acf' key to REST response
 */
add_action('rest_api_init', function () {
    register_rest_field('okazje', 'acf', array(
        'get_callback' => function ($post) {
            return get_fields($post['id']);
        },
        'update_callback' => function ($value, $post) {
            if (is_array($value)) {
                foreach ($value as $field_name => $field_value) {
                    update_field($field_name, $field_value, $post->ID);
                }
            }
            return true;
        },
        'schema' => array(
            'type' => 'object',
            'context' => array('view', 'edit')
        )
    ));
});

/**
 * Also support 'meta' key for backwards compatibility
 */
add_filter('rest_pre_insert_okazje', function ($prepared_post, $request) {
    return $prepared_post;
}, 10, 2);

/**
 * Handle meta updates after post is saved
 */
add_action('rest_after_insert_okazje', function ($post, $request, $creating) {
    $params = $request->get_params();

    // Handle 'acf' key - use update_post_meta (works without ACF field keys)
    if (isset($params['acf']) && is_array($params['acf'])) {
        foreach ($params['acf'] as $field_name => $field_value) {
            update_post_meta($post->ID, $field_name, $field_value);
        }
    }

    // Handle 'meta' key (fallback)
    if (isset($params['meta']) && is_array($params['meta'])) {
        foreach ($params['meta'] as $field_name => $field_value) {
            update_post_meta($post->ID, $field_name, $field_value);
        }
    }

    // Handle 'fields' key (another fallback)
    if (isset($params['fields']) && is_array($params['fields'])) {
        foreach ($params['fields'] as $field_name => $field_value) {
            update_post_meta($post->ID, $field_name, $field_value);
        }
    }

}, 10, 3);

/**
 * Custom endpoint for flight deals
 */
add_action('rest_api_init', function () {
    register_rest_route('flight-deals/v1', '/create', array(
        'methods' => 'POST',
        'callback' => 'fd_create_okazja',
        'permission_callback' => function () {
            return current_user_can('edit_posts');
        }
    ));
});

function fd_create_okazja($request)
{
    $params = $request->get_params();

    // Create post
    $post_data = array(
        'post_type' => 'okazje',
        'post_title' => sanitize_text_field($params['title'] ?? ''),
        'post_content' => wp_kses_post($params['content'] ?? ''),
        'post_status' => sanitize_text_field($params['status'] ?? 'draft'),
    );

    $post_id = wp_insert_post($post_data);

    if (is_wp_error($post_id)) {
        return new WP_Error('create_failed', 'Could not create post', array('status' => 500));
    }

    // Save ACF fields using update_post_meta (works with field names)
    $acf_fields = $params['acf'] ?? $params['fields'] ?? $params['meta'] ?? array();

    foreach ($acf_fields as $field_name => $field_value) {
        update_post_meta($post_id, $field_name, $field_value);
    }

    return array(
        'id' => $post_id,
        'success' => true,
        'edit_url' => admin_url("post.php?post=$post_id&action=edit")
    );
}
